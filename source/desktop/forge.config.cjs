const { access, copyFile } = require('node:fs/promises');
const path = require('node:path');

const engine = process.env.SKYTUNE_FORGE_ENGINE;
const artwork = path.resolve(__dirname, '../wizard/assets/runway.png');

module.exports = {
  outDir: process.env.SKYTUNE_FORGE_OUT || '../dist/forge',
  packagerConfig: {
    name: 'SkyTune',
    executableName: 'SkyTune',
    appCopyright: 'Copyright © 2026 Sierra Originals. All rights reserved.',
    icon: path.resolve(__dirname, '../assets/app.ico'),
    electronZipDir: process.env.SKYTUNE_ELECTRON_ZIP_DIR,
    extraResource: engine ? [engine] : [],
    ignore: [/^\/node_modules(?:\/|$)/, /^\/(?:forge\.config\.cjs|package-lock\.json|\.gitignore)$/],
    win32metadata: {
      CompanyName: 'Sierra Originals',
      FileDescription: 'SkyTune graphics optimiser for Microsoft Flight Simulator',
      InternalName: 'SkyTune',
      OriginalFilename: 'SkyTune.exe',
    },
    afterCopy: [({ buildPath }) => copyFile(artwork, path.join(buildPath, 'runway.png'))],
  },
  hooks: {
    async prePackage() {
      if (!engine || !process.env.SKYTUNE_ELECTRON_ZIP_DIR) {
        throw new Error('Run build_desktop.ps1 to compile Trimline and verify the local Electron archive before packaging.');
      }
      await access(path.join(engine, 'Trimline.exe'));
    },
    async preStart() {
      await copyFile(artwork, path.join(__dirname, 'runway.png'));
    },
  },
};
