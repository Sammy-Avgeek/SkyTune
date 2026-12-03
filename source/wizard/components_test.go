package main

import (
	"strings"
	"testing"
)

func TestActualComponentProgressAndReadyResponse(t *testing.T) {
	var phases []string
	source := "{\"component_progress\":{\"phase\":\"download\",\"percent\":50}}\n" +
		"{\"component_progress\":{\"phase\":\"extract\",\"percent\":100}}\n" +
		"{\"component_progress\":{\"phase\":\"verify\",\"percent\":100}}\n" +
		"{\"id\":1,\"result\":{\"ready\":true}}\n"
	err := readNRProgress(strings.NewReader(source), func(p componentProgress) { phases = append(phases, p.Phase) })
	if err != nil || strings.Join(phases, ",") != "download,extract,verify" {
		t.Fatalf("progress=%v error=%v", phases, err)
	}
}

func TestComponentProgressDoesNotImplySuccessfulInstallation(t *testing.T) {
	for _, source := range []string{
		"{\"component_progress\":{\"phase\":\"download\",\"percent\":100}}\n",
		"{\"component_progress\":{\"phase\":\"unknown\",\"percent\":50}}\n",
		"{\"component_progress\":{\"phase\":\"download\",\"percent\":101}}\n",
		"{\"error\":\"checksum failed\"}\n", "not json\n",
	} {
		if err := readNRProgress(strings.NewReader(source), nil); err == nil {
			t.Fatalf("accepted %s", source)
		}
	}
}
