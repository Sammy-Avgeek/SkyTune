"""Entry point for the paid build. The free PyInstaller command does not include this file."""
import msfs_tweaker as app
import skytune_pro

app.EDITION = "pro"
app.PRO = skytune_pro
app.APP_NAME = "SkyTune Pro for MSFS 2020/2024"
app.SHORT_NAME = "SkyTune Pro"

if __name__ == "__main__":
    app.main()
