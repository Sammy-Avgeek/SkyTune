"""Known MSFS 2024 UserCfg values from published creator settings."""

import msfs_tweaker as sim


EASYJET = sim.easyjet_values()
ADDONS_COMMON = {
    "Graphics/RaytracedShadows/Enabled": 0, "Graphics/DisplacementMapping/Enabled": 0,
    "Graphics/VolumetricClouds/Quality": 2, "Graphics/Procedural/TreesQuality": 2,
    "Graphics/WindShield/Quality": 1, "Graphics/HeightFieldShadows/Size": 256,
    "Graphics/ObjectsLoD/LoDFactor": 1.0,
}

SETUPS = {
    "airnott-midrange": ("AirNOTT · RTX 3070 / 8 GB", "The creator’s December 2024 mid-range guide, tested with Ryzen 5600X, RTX 3070 and 32 GB RAM. Terrain LOD 75 and low textures leave more VRAM for complex airports. Check the source for its original test conditions.",
                         "https://www.youtube.com/watch?v=MzI1Gd9iGRM", {
                             "Graphics/Terrain/LoDFactor": .75, "Graphics/ObjectsLoD/LoDFactor": 1.0,
                             "Graphics/OffscreenTerrainPreCaching/Quality": 3, "Graphics/DisplacementMapping/Enabled": 1,
                             "Graphics/Buildings/Quality": 2, "Graphics/Procedural/TreesQuality": 1,
                             "Graphics/Procedural/PlantsQuality": 2, "Graphics/Procedural/RocksQuality": 2,
                             "Graphics/Procedural/GrassQuality": 2, "Graphics/VolumetricClouds/Quality": 2,
                             "Graphics/Texture/Quality": 3, "Graphics/Texture/MaxAnisotropy": 8,
                             "Graphics/Water/FFTSize": 256, "Graphics/RaytracedShadows/Enabled": 0,
                             "Graphics/Shadows/Size": 1536, "Graphics/HeightFieldShadows/Size": 512,
                             "Graphics/ContactShadows/Quality": 1, "Graphics/SSAO/Quality": 2,
                             "Graphics/ReflectionProbe/Size": 256, "Graphics/SSR/Quality": 2,
                             "Graphics/VolumetricLights/Quality": 1, "Graphics/GlassCockpitsRefreshRate/Quality": 2,
                         }),
    "twotone-lod": ("TwoToneMurphy · LOD & VRAM", "Four settings explicitly chosen in the performance walkthrough: terrain LOD 210, object LOD 140, high textures and high glass-cockpit refresh. The guide recommends testing LOD in small steps; other graphics settings stay as they are.",
                    "https://www.youtube.com/watch?v=84Rwa2yucuQ&t=170s", {
                        "Graphics/Terrain/LoDFactor": 2.1, "Graphics/ObjectsLoD/LoDFactor": 1.4,
                        "Graphics/Texture/Quality": 1, "Graphics/GlassCockpitsRefreshRate/Quality": 2,
                    }),
    "dazza-msfs24": ("DAZZA · MSFS 2024", "Graphics from DAZZA’s TikTok slides. Original PC: Ryzen 9800X3D, RTX 5070 Ti, 32 GB RAM. Terrain LOD 400, ultra clouds and ray-traced shadows are demanding. Display, frame generation and traffic stay yours.",
                     "https://www.tiktok.com/@flightsim_dazza/photo/7674588176077425942", {
                         "Graphics/Terrain/LoDFactor": 4.0, "Graphics/ObjectsLoD/LoDFactor": 1.0,
                         "Graphics/OffscreenTerrainPreCaching/Quality": 2, "Graphics/DisplacementMapping/Enabled": 1,
                         "Graphics/Buildings/Quality": 1, "Graphics/Procedural/TreesQuality": 1,
                         "Graphics/Procedural/PlantsQuality": 1, "Graphics/Procedural/RocksQuality": 1,
                         "Graphics/Procedural/GrassQuality": 1, "Graphics/VolumetricClouds/Quality": 3,
                         "Graphics/Texture/Quality": 2, "Graphics/Texture/MaxAnisotropy": 16,
                         "Graphics/Water/FFTSize": 128, "Graphics/RaytracedShadows/Enabled": 1,
                         "Graphics/Shadows/Size": 768, "Graphics/HeightFieldShadows/Size": 128,
                         "Graphics/ContactShadows/Quality": 0, "Graphics/WindShield/Quality": 2,
                         "Graphics/SSAO/Quality": 2, "Graphics/ReflectionProbe/Size": 192,
                         "Graphics/SSR/Quality": 1, "Graphics/VolumetricLights/Quality": 1,
                         "Graphics/GlassCockpitsRefreshRate/Quality": 2,
                     }),
    "alpha-2026": ("Alpha Originals · 2026", "From Alpha+’s 2026 guide (4:43–8:35): medium buildings/trees, high clouds, low textures. Terrain LOD starts at 50; the creator uses MSFS AutoFPS separately. Display, motion blur and traffic choices stay yours.",
                   "https://www.youtube.com/watch?v=lp9j8rsnyTg&t=283s", {
                       "Graphics/Terrain/LoDFactor": .5, "Graphics/ObjectsLoD/LoDFactor": 1.0,
                       "Graphics/OffscreenTerrainPreCaching/Quality": 3, "Graphics/DisplacementMapping/Enabled": 0,
                       "Graphics/Buildings/Quality": 1, "Graphics/Procedural/TreesQuality": 1,
                       "Graphics/Procedural/PlantsQuality": 0, "Graphics/Procedural/RocksQuality": 0,
                       "Graphics/Procedural/GrassQuality": 0, "Graphics/VolumetricClouds/Quality": 2,
                       "Graphics/Texture/Quality": 3, "Graphics/Texture/MaxAnisotropy": 16,
                       "Graphics/Water/FFTSize": 128, "Graphics/RaytracedShadows/Enabled": 0,
                       "Graphics/Shadows/Size": 768, "Graphics/HeightFieldShadows/Size": 512,
                       "Graphics/ContactShadows/Quality": 0, "Graphics/WindShield/Quality": 1,
                       "Graphics/GlassCockpitsRefreshRate/Quality": 2,
                   }),
    "easyjet-su7": ("EasyjetSimPilot · SU7", "Graphics settings shown in the creator’s SU7 video.", sim.EASYJET_URL, EASYJET),
    "easyjet-8gb": ("EasyjetSimPilot · 8 GB", "SkyTune’s lighter adaptation with lower terrain detail and shader load.",
                   sim.EASYJET_URL, sim.easyjet_8gb_values()),
    "addons-8gb": ("MSFS Addons · 6–8 GB", "Lower texture memory use and a starting terrain LOD of 100.",
                   "https://msfsaddons.com/msfs-2024-faq/best-graphics-settings/",
                   {**ADDONS_COMMON, "Graphics/Terrain/LoDFactor": 1.0, "Graphics/Texture/Quality": 2}),
    "addons-12gb": ("MSFS Addons · 12 GB", "High textures and a starting terrain LOD of 150.",
                    "https://msfsaddons.com/msfs-2024-faq/best-graphics-settings/",
                    {**ADDONS_COMMON, "Graphics/Terrain/LoDFactor": 1.5, "Graphics/Texture/Quality": 1}),
    "pc-guide": ("PC Guide · Performance", "Lower scenery distance, medium clouds and a lighter cockpit refresh rate.",
                 "https://www.pcguide.com/software/guide/best-settings-for-microsoft-flight-simulator-2024/", {
                     "Graphics/Terrain/LoDFactor": .5, "Graphics/ObjectsLoD/LoDFactor": .5,
                     "Graphics/OffscreenTerrainPreCaching/Quality": 0, "Graphics/DisplacementMapping/Enabled": 0,
                     "Graphics/Buildings/Quality": 1, "Graphics/Procedural/TreesQuality": 1,
                     "Graphics/Procedural/PlantsQuality": 1, "Graphics/Procedural/RocksQuality": 1,
                     "Graphics/Procedural/GrassQuality": 1, "Graphics/VolumetricClouds/Quality": 1,
                     "Graphics/Texture/Quality": 2, "Graphics/Texture/MaxAnisotropy": 4,
                     "Graphics/Water/FFTSize": 128, "Graphics/RaytracedShadows/Enabled": 0,
                     "Graphics/Shadows/Size": 1024, "Graphics/HeightFieldShadows/Size": 256,
                     "Graphics/ContactShadows/Quality": 1, "Graphics/WindShield/Quality": 2,
                     "Graphics/SSAO/Quality": 1, "Graphics/ReflectionProbe/Size": 192,
                     "Graphics/SSR/Quality": 1, "Graphics/VolumetricLights/Quality": 1,
                     "Graphics/GlassCockpitsRefreshRate/Quality": 0,
                 }),
    "merdenomsx-su3": ("MerDeNomsX · RTX 5080", "High-end SU3 community setup with ultra clouds and textures. The original used separate LOD management.",
                       "https://www.reddit.com/r/flightsim/comments/1mxozfd/guide_msfs2024_su3_settings_that_work_for_me_5080/", {
                           "Graphics/OffscreenTerrainPreCaching/Quality": 3, "Graphics/DisplacementMapping/Enabled": 1,
                           "Graphics/Buildings/Quality": 2, "Graphics/Procedural/TreesQuality": 2,
                           "Graphics/Procedural/PlantsQuality": 2, "Graphics/Procedural/RocksQuality": 2,
                           "Graphics/Procedural/GrassQuality": 2, "Graphics/VolumetricClouds/Quality": 3,
                           "Graphics/Texture/Quality": 0, "Graphics/Texture/MaxAnisotropy": 16,
                           "Graphics/Water/FFTSize": 256, "Graphics/RaytracedShadows/Enabled": 1,
                           "Graphics/Shadows/Size": 2048, "Graphics/HeightFieldShadows/Size": 1024,
                           "Graphics/ContactShadows/Quality": 2, "Graphics/WindShield/Quality": 2,
                           "Graphics/SSAO/Quality": 2, "Graphics/ReflectionProbe/Size": 256,
                           "Graphics/SSR/Quality": 2, "Graphics/VolumetricLights/Quality": 2,
                           "Graphics/GlassCockpitsRefreshRate/Quality": 2,
                       }),
}


def public_setups():
    return [{"id": key, "name": title, "notes": notes, "source": link}
            for key, (title, notes, link, _) in SETUPS.items()]
