package installstate

import (
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"time"

	"golang.org/x/sys/windows"
	"golang.org/x/sys/windows/registry"
)

const uninstallBase = `Software\Microsoft\Windows\CurrentVersion\Uninstall`

// A stable entry per install folder lets an upgrade replace its entry in place.
func registryPath(folder string) string {
	hash := sha256.Sum256([]byte(strings.ToLower(filepath.Clean(folder))))
	return fmt.Sprintf(`%s\SkyTune-%x`, uninstallBase, hash[:16])
}

func manifestChecksum(manifest Manifest) string {
	encoded, _ := json.Marshal(manifest)
	return fmt.Sprintf("%x", sha256.Sum256(encoded))
}

func Lock(folder string) (func(), error) {
	name, err := windows.UTF16PtrFromString(`Local\` + filepath.Base(registryPath(folder)))
	if err != nil {
		return nil, err
	}
	mutex, err := windows.CreateMutex(nil, false, name)
	if err != nil && !errors.Is(err, windows.ERROR_ALREADY_EXISTS) {
		return nil, err
	}
	runtime.LockOSThread()
	state, err := windows.WaitForSingleObject(mutex, 10000)
	if err != nil || (state != windows.WAIT_OBJECT_0 && state != windows.WAIT_ABANDONED) {
		windows.CloseHandle(mutex)
		runtime.UnlockOSThread()
		return nil, errors.New("another SkyTune setup or uninstall is already in progress")
	}
	return func() {
		windows.ReleaseMutex(mutex)
		windows.CloseHandle(mutex)
		runtime.UnlockOSThread()
	}, nil
}

func Verify(folder string, manifest Manifest) error {
	key, err := registry.OpenKey(registry.CURRENT_USER, registryPath(folder), registry.QUERY_VALUE)
	if err != nil {
		return err
	}
	defer key.Close()
	location, _, err := key.GetStringValue("InstallLocation")
	if err != nil || !strings.EqualFold(location, folder) {
		return errors.New("Windows does not register SkyTune at this folder")
	}
	id, _, err := key.GetStringValue("SkyTuneInstallID")
	if err != nil || id != manifest.ID {
		return errors.New("the SkyTune installation has changed; start uninstall again from Settings")
	}
	checksum, _, err := key.GetStringValue("SkyTuneManifestSHA256")
	if err != nil || checksum != manifestChecksum(manifest) {
		return errors.New("the SkyTune installation record changed; run SkyTune Setup to repair it")
	}
	return nil
}

func Register(folder string, manifest Manifest) error {
	keyPath := registryPath(folder)
	key, existed, err := registry.CreateKey(registry.CURRENT_USER, keyPath, registry.SET_VALUE)
	if err != nil {
		return err
	}
	complete := false
	defer func() {
		key.Close()
		if !complete && !existed {
			_ = registry.DeleteKey(registry.CURRENT_USER, keyPath)
		}
	}()
	command := `"` + filepath.Join(folder, Uninstaller) + `"`
	stringsToSet := []struct{ field, value string }{
		{"DisplayVersion", manifest.Version}, {"Publisher", "SkyTune"}, {"InstallLocation", folder},
		{"DisplayIcon", `"` + filepath.Join(folder, "SkyTune.exe") + `",0`},
		{"UninstallString", command}, {"QuietUninstallString", command + " --quiet"},
		{"InstallDate", time.Now().Format("20060102")}, {"SkyTuneInstallID", manifest.ID},
		{"SkyTuneManifestSHA256", manifestChecksum(manifest)},
	}
	for _, entry := range stringsToSet {
		if err := key.SetStringValue(entry.field, entry.value); err != nil {
			return err
		}
	}
	for field, value := range map[string]uint32{"EstimatedSize": uint32(manifest.SizeKB), "NoModify": 1, "NoRepair": 1} {
		if err := key.SetDWordValue(field, value); err != nil {
			return err
		}
	}
	if err := key.SetStringValue("DisplayName", "SkyTune"); err != nil {
		return err
	}
	complete = true
	return nil
}

func Unregister(folder string, manifest Manifest) error {
	if err := Verify(folder, manifest); err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return nil
		}
		return err
	}
	return registry.DeleteKey(registry.CURRENT_USER, registryPath(folder))
}
