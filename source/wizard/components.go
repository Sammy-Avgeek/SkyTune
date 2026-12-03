package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"io"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

type componentProgress struct {
	Phase   string `json:"phase"`
	Percent int    `json:"percent"`
}

func readNRProgress(source io.Reader, changed func(componentProgress)) error {
	scanner := bufio.NewScanner(source)
	scanner.Buffer(make([]byte, 4096), 32768)
	ready := false
	for scanner.Scan() {
		var reply struct {
			Progress *componentProgress `json:"component_progress"`
			Error    string             `json:"error"`
			Result   struct {
				Ready bool `json:"ready"`
			} `json:"result"`
		}
		if err := json.Unmarshal(scanner.Bytes(), &reply); err != nil {
			return err
		}
		if reply.Error != "" {
			return errors.New(reply.Error)
		}
		if reply.Progress != nil {
			p := *reply.Progress
			if p.Percent < 0 || p.Percent > 100 || (p.Phase != "download" && p.Phase != "extract" && p.Phase != "verify") {
				return errors.New("Invalid component progress response.")
			}
			if changed != nil {
				changed(p)
			}
		}
		ready = ready || reply.Result.Ready
	}
	if err := scanner.Err(); err != nil {
		return err
	}
	if !ready {
		return errors.New("NR preparation did not finish. Use the in-app manual installation guide.")
	}
	return nil
}

func prepareNR(parent context.Context, executable string, changed func(componentProgress)) error {
	ctx, cancel := context.WithTimeout(parent, 30*time.Minute)
	defer cancel()
	helper := filepath.Join(filepath.Dir(executable), "resources", "trimline", "Trimline.exe")
	command := exec.CommandContext(ctx, helper)
	command.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
	command.Stdin = strings.NewReader("{\"id\":1,\"action\":\"prepare_nr_components\",\"params\":{\"report_progress\":true}}\n")
	output, err := command.StdoutPipe()
	if err != nil {
		return err
	}
	if err = command.Start(); err != nil {
		return err
	}
	readErr := readNRProgress(output, changed)
	if readErr != nil {
		cancel()
	}
	waitErr := command.Wait()
	if readErr != nil {
		return readErr
	}
	return waitErr
}
