// The elevated recorder runs one fixed, verified tool for a bounded duration.
package main

import (
	"crypto/sha256"
	"encoding/hex"
	"flag"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"golang.org/x/sys/windows"
)

const presentMonHash = "b2a706bc6ad475749e3b7e3409263aa1e6906d45bdcf993f6dbc0f660188f1af"

func validProcess(value string) bool {
	if len(value) < 5 || len(value) > 240 || value != strings.TrimSpace(value) || strings.HasPrefix(value, "-") ||
		!strings.HasSuffix(strings.ToLower(value), ".exe") || strings.ContainsAny(value, "<>:\"/\\|?*") {
		return false
	}
	for _, character := range value {
		if character < 32 {
			return false
		}
	}
	return true
}

func run() int {
	folder := flag.String("folder", "", "")
	edition := flag.String("edition", "", "")
	gameProcess := flag.String("process", "", "")
	processID := flag.Uint("process-id", 0, "")
	seconds := flag.Int("seconds", 0, "")
	flag.Parse()
	if flag.NArg() != 0 || (*seconds != 30 && *seconds != 60 && *seconds != 90) || uint64(*processID) > 0xFFFFFFFF {
		return 10
	}
	process := map[string]string{"2020": "FlightSimulator.exe", "2024": "FlightSimulator2024.exe"}[*edition]
	if *gameProcess != "" {
		if *edition != "" || !validProcess(*gameProcess) {
			return 10
		}
		process = *gameProcess
	}
	directory, err := filepath.Abs(*folder)
	if err != nil || process == "" || !strings.HasPrefix(filepath.Base(directory), "capture-") ||
		!strings.EqualFold(filepath.Base(filepath.Dir(directory)), "performance") ||
		!strings.EqualFold(filepath.Base(filepath.Dir(filepath.Dir(directory))), "SkyTune") {
		return 10
	}
	for current := directory; ; current = filepath.Dir(current) {
		pointer, err := windows.UTF16PtrFromString(current)
		if err != nil {
			return 10
		}
		attributes, err := windows.GetFileAttributes(pointer)
		if err != nil || attributes&windows.FILE_ATTRIBUTE_REPARSE_POINT != 0 {
			return 10
		}
		if filepath.Dir(current) == current {
			break
		}
	}
	ownExe, err := os.Executable()
	if err != nil {
		return 10
	}
	binary := filepath.Join(filepath.Dir(ownExe), "PresentMon.exe")
	file, err := os.Open(binary)
	if err != nil {
		return 10
	}
	hash := sha256.New()
	_, err = io.Copy(hash, file)
	file.Close()
	if err != nil || hex.EncodeToString(hash.Sum(nil)) != presentMonHash {
		return 10
	}
	output, err := os.OpenFile(filepath.Join(directory, "frames.csv"), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return 10
	}
	defer output.Close()
	errors, err := os.OpenFile(filepath.Join(directory, "capture.log"), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return 10
	}
	defer errors.Close()
	session := "SkyTune-" + filepath.Base(directory)
	targetOption, targetValue := "--process_name", process
	if *processID > 0 {
		targetOption, targetValue = "--process_id", flag.Lookup("process-id").Value.String()
	}
	command := exec.Command(binary, targetOption, targetValue, "--output_stdout", "--no_console_stats",
		"--v1_metrics", "--no_track_input", "--no_track_gpu", "--no_track_display",
		"--delay", "8", "--timed", flag.Lookup("seconds").Value.String(), "--terminate_after_timed", "--session_name", session)
	command.Stdout, command.Stderr = output, errors
	command.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
	if command.Start() != nil {
		return 10
	}
	defer command.Process.Kill()
	done := make(chan error, 1)
	go func() { done <- command.Wait() }()
	ticker := time.NewTicker(100 * time.Millisecond)
	defer ticker.Stop()
	deadline := time.Now().Add(time.Duration(*seconds+25) * time.Second)
	for {
		select {
		case err := <-done:
			if err != nil {
				return 6
			}
			return 0
		case <-ticker.C:
			_, cancel := os.Stat(filepath.Join(directory, "cancel"))
			if cancel == nil || time.Now().After(deadline) {
				stop := exec.Command(binary, "--session_name", session, "--terminate_existing_session")
				stop.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
				stop.Start()
				select {
				case <-done:
				case <-time.After(2 * time.Second):
					command.Process.Kill()
					<-done
				}
				if stop.Process != nil {
					stop.Process.Kill()
					stop.Wait()
				}
				return 2
			}
		}
	}
}

func main() { os.Exit(run()) }
