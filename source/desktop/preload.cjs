const { contextBridge, ipcRenderer } = require('electron');

const commands = ['savedDrafts', 'saveDraft', 'resumeDraft', 'discardDraft', 'scan', 'browse', 'hardware', 'preview', 'creatorSource', 'apply', 'undo', 'scanAdvice', 'reviewAdvice',
  'backupHistory', 'backupPreview', 'restoreBackup', 'scanCaches', 'suggestCaches', 'clearCaches',
  'profiles', 'saveProfile', 'importProfile', 'exportProfile', 'reviewProfile', 'deleteProfile',
  'flightTests', 'saveFlightTest', 'compareFlightTests', 'reviewFlightTest', 'deleteFlightTest',
  'scanUpdates', 'cleanUpdates', 'reviewCommunity', 'restoreCommunity', 'scanNvidia', 'reviewNvidia', 'applyNvidia', 'openNvidia',
  'dashboard', 'toolHealth', 'preferences', 'savePreferences', 'openDataFolder', 'exportSupport', 'selectSettings',
  'trialStatus', 'startTrial', 'finishTrial', 'endTrial', 'exportComparison',
  'startCapture', 'captureStatus', 'cancelCapture', 'setCaptureShortcut', 'flightDetails', 'exportFlightTest',
  'simulatorLibrary', 'updateSimulator', 'removeSimulator', 'openSimulatorFolder', 'preflight', 'savePreflight',
  'preflightTask', 'finishPreflight', 'finishSetup', 'sessionHistory', 'exportSessionHistory',
  'openNrFiles', 'scanDlss5', 'attachDlss5', 'reviewDlss5', 'applyDlss5', 'openDlss5Guide', 'openCreatorChannel', 'displayControls', 'reviewDisplay',
  'advancedControls', 'reviewAdvanced', 'aiSettings', 'saveAiSettings', 'removeAiKey', 'appUpdateStatus', 'checkAppUpdates', 'openAppRelease'];
commands.push('nrFilesStatus', 'nrLooks', 'saveNrLook', 'removeNrLook', 'reviewNrLook');
commands.push('gameLibrary', 'discoverGames', 'addGame', 'updateGame', 'removeGame', 'launchGame', 'openGameFolder',
  'gameBenchmarks', 'startGameCapture', 'saveGameBenchmark', 'compareGameBenchmarks', 'exportGameComparison',
  'scanGameNvidia', 'reviewGameNvidia', 'applyGameNvidia');
const api = Object.fromEntries(commands.map(name => [name,
  (...args) => ipcRenderer.invoke(`skytune:${name}`, ...args),
 ]));
api.onEngineState = callback => {
  if (typeof callback !== 'function') return;
  const listener = (_event, info) => callback({ connected: info.connected === true });
  ipcRenderer.on('skytune:engineState', listener);
  return () => ipcRenderer.removeListener('skytune:engineState', listener);
};
api.onCaptureShortcut = callback => {
  if (typeof callback !== 'function') return;
  const listener = () => callback();
  ipcRenderer.on('skytune:captureShortcut', listener);
  return () => ipcRenderer.removeListener('skytune:captureShortcut', listener);
};
contextBridge.exposeInMainWorld('skyTune', api);
