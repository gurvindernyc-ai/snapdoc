# writes the Ep13 YouTube description (chapters from the timeline)
import json
T = json.load(open('/home/claude/wg/timeline.json'))['T0']
def m(s): x = 0 if s == 's01' else int(T[s]); return f'{x // 60}:{x % 60:02d}'
CH = [('s01', 'A hydrogen bomb lost in 1965'), ('s03', '~2,560 m: USS Thresher'), ('s05', '>3,000 m: USS Scorpion'), ('s06', '3,800 m: the Titanic, and Air France 447'),
      ('s08', '4,300 m: Apollo 11 rocket engines'), ('s09', '4,900 m: the lost B43 bomb'), ('s11', '~6,000 m: Apollo 13 plutonium'),
      ('s13', '6,865 m: the deepest shipwreck'), ('s14', '9,990 m: the robot that imploded'), ('s15', '10,898 m: a plastic bag'), ('s16', 'Pollution inside trench animals')]
txt = f"""We've left submarines, rocket engines, a hydrogen bomb and a plastic bag in the deep ocean. Here they are, in order of depth, on a to-scale ladder down to 11 km.

USS Thresher lies about 2,560 m down with its reactor (Navy sampling found no evidence of release from the fuel). USS Scorpion lies more than 3,000 m down. The Titanic is at about 3,800 m, and Air France 447 was found at 3,900 m. In 2013, parts of Apollo 11's F-1 engines were raised from about 4,300 m. In 1965 an A-4E Skyhawk carrying a B43 hydrogen bomb rolled off USS Ticonderoga into water about 16,000 ft (~4,900 m) deep; the bomb was never recovered and the loss became public in 1989. Apollo 13's plutonium fuel cask is believed to lie in the Tonga Trench at about 20,000 ft. USS Johnston (6,456 m) and USS Samuel B. Roberts (6,865 m, the deepest shipwreck ever found) were sunk in the Battle off Samar in 1944. The robot Nereus was lost at 9,990 m in the Kermadec Trench, and a plastic bag was recorded at 10,898 m in the Mariana Trench. Even deeper than objects: PCBs and plastic fibres inside trench amphipods.

3D scenes are simplified reconstructions and illustrations, not footage (the real B43 bomb has never been located). The depth bar is to scale. Narration is AI-generated (Kokoro TTS).

Chapters
""" + '\n'.join(f'{m(s)} {n}' for s, n in CH) + """

Sources
- NHHC, USS Thresher (SSN-593): https://www.history.navy.mil/content/history/museums/nmusn/explore/photography/ships-us/ships-usn-t/uss-thresher-ssn-593.html
- Naval Nuclear Propulsion Program, report NT-26-1 (environmental monitoring, Thresher and Scorpion): https://www.energy.gov/documents/nt-26-1-environmental-monitoring-and-disposal-radioactive-wastes-us-naval-nuclear-powered
- NHHC, USS Scorpion (SSN-589): https://www.history.navy.mil/browse-by-topic/ships/submarines/scorpion-ssn-589.html
- Federation of American Scientists, Nuclear weapons at sea: https://fas.org/publication/nuclear-weapons-at-sea/
- NOAA, Titanic expedition (3,800 m): https://sanctuaries.noaa.gov/maritime/titanic/2010_expedition.html
- BEA, Air France 447 investigation: https://bea.aero/en/investigation-reports/notified-events/detail/accident-to-the-airbus-a330-203-registered-f-gzcp-and-operated-by-air-france-occured-on-06-01-2009-in-the-atlantic-ocean/
- Space.com (2013), Apollo 11 F-1 engine identified: https://www.space.com/22044-apollo-rocket-engines-bezos.html
- USNI Naval History (Dec 2019), "Skyhawk Down": https://www.usni.org/magazines/naval-history/2019/december/skyhawk-down
- Deseret News / AP (8 May 1989): https://www.deseret.com/1989/5/8/18806082/
- NASA, radioisotope power systems safety (Apollo 13): https://science.nasa.gov/planetary-science/programs/radioisotope-power-systems/safety
- INL, Atomic Power in Space, ch. 5-6: https://inl.gov/content/uploads/2026/03/Atomic-Power-in-Space-A-History_Chapters_5-6.pdf
- UN document A/AC.105/L.102 (1978): https://www.unoosa.org/res/oosadoc/data/documents/1978/aac_105l/aac_105l_102_0_html/AC105_L102E.pdf
- NHHC, USS Johnston (DD-557) wreck confirmed: https://history.navy.mil/news-and-events/news/2021/wreckage-confirmed-as-heroic-uss-johnston--dd-557-.html
- Guinness World Records, deepest shipwreck: https://www.guinnessworldrecords.com/world-records/deepest-shipwreck
- WHOI, Nereus lost: https://www.whoi.edu/press-room/news-release/nereus-lost
- Chiba, S. et al. (2018). Human footprint in the abyss: 30 year records of deep-sea plastic debris. Marine Policy 96. Guinness: https://www.guinnessworldrecords.com/world-records/562338-deepest-plastic-debris-found-in-the-sea
- Guinness World Records, deepest point in the sea (Challenger Deep ~10,935 m): https://www.guinnessworldrecords.com/world-records/deepest-point-in-the-sea
- Jamieson, A.J. et al. (2017). Bioaccumulation of persistent organic pollutants in the deepest ocean fauna. Nature Ecology & Evolution 1, 0051. https://www.nature.com/articles/s41559-016-0051
- UNEP, "Extraordinary levels of toxic chemicals in deepest ocean fauna" (50x comparison)
- Bell, K.L.C. et al. (2025). How little we've seen: a visual coverage estimate of the deep seafloor. Science Advances (NPR summary: https://www.npr.org/2025/05/07/nx-s1-5387502/deep-seafloor-ocean-mapped-rhode-island)
- Jamieson, A.J. et al. (2019). Microplastics and synthetic particles ingested by deep-sea amphipods in six of the deepest marine ecosystems on Earth. Royal Society Open Science. https://pmc.ncbi.nlm.nih.gov/articles/PMC6408374/

More: What Lives 11 km Under the Ocean? https://www.youtube.com/watch?v=vb_S-V32k0o

#deepsea #ocean #history #science #documentary"""
open('/home/claude/snapdoc/pipeline/deepest/yt_description.txt', 'w').write(txt); print(len(txt)); print(txt[txt.index('Chapters'):txt.index('Sources')])
