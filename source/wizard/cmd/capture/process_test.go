package main

import "testing"

func TestProcessNamesAreDataNotLaunchCommands(t *testing.T) {
	for _, name := range []string{"Game.exe", "Racing Game.exe", "FlightSimulator2024.exe"} {
		if !validProcess(name) {
			t.Errorf("rejected valid process %q", name)
		}
	}
	for _, name := range []string{"", "../game.exe", "C:\\game.exe", "--output_stdout.exe", "game.exe\n", "game.exe:stream", "a.exe /run"} {
		if validProcess(name) {
			t.Errorf("accepted unsafe process %q", name)
		}
	}
}
