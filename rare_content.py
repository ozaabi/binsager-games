"""Read individually authored Arabic prompts; topic-specific sources are retained.
Rarity is editorial. Arabic variants are checked against the answer catalogue.
"""
from pathlib import Path
from urllib.parse import quote
ROWS=[]
category=None
for line in Path(__file__).with_name('rare_content.tsv').read_text(encoding='utf-8').splitlines():
    if not line or line.startswith('#'):continue
    if line.startswith('@'):
        category=line[1:]
        continue
    key,level,source,text,answers=line.split('~')
    assert category and level in ('easy','medium','hard')
    url='https://en.wikipedia.org/wiki/'+quote(source.replace(' ','_'),safe='()')
    primary={
        'asian-champions':'https://assets.the-afc.com/Corporate_Page/Technical/Post-Tournament-Report/AFC-Asian-Cup-Qatar-2023%E2%84%A2-Post-Tournament-Report.pdf#page=22',
        'football-restarts':'https://www.theifab.com/laws/latest/',
        'football-line':'https://www.theifab.com/laws/latest/the-field-of-play/',
        'football-card':'https://www.theifab.com/laws/latest/the-players-equipment/',
        'football-fouls':'https://www.theifab.com/laws/latest/fouls-and-misconduct/',
        'science-alkali':'https://iupac.org/what-we-do/periodic-table-of-elements/',
        'science-alkaline':'https://iupac.org/what-we-do/periodic-table-of-elements/',
        'science-magnesium':'https://www.bipm.org/en/measurement-units/si-derived-units',
        'uae-heritage-unesco':'https://ich.unesco.org/en/state/united-arab-emirates-AE?info=elements-on-the-lists',
        'uae-folk':'https://ich.unesco.org/en/RL/al-ayyala-a-traditional-performing-art-of-the-sultanate-of-oman-and-the-united-arab-emirates-01012',
        'uae-crafts':'https://ich.unesco.org/en/RL/al-talli-traditional-embroidery-skills-in-the-united-arab-emirates-01712',
        'space-sun':'https://science.nasa.gov/sun/facts/',
        'space-telescopes':'https://science.nasa.gov/astrophysics/',
        'space-shuttles':'https://www.nasa.gov/space-shuttle/',
    }
    ROWS.append((key,category,level,text,answers,primary.get(key,url)))

# Related prompts share a match/week family when they substantially overlap.
TOPICS={
 'football-attack':'football-positions','football-defense':'football-positions','football-midfield':'football-positions',
 'football-england-stadium':'football-stadiums','football-spain-clubs':'football-clubs','football-italy-clubs':'football-clubs','football-germany-champs':'football-clubs','football-english-champs':'football-clubs','football-portugal-titles':'football-clubs','football-dutch-titles':'football-clubs',
 'football-arab-worldcup':'world-cup-history','football-brazil-stars':'world-cup-history','football-world-golden':'world-cup-awards','football-worldcup-trophies':'world-cup-awards',
 'geo-baltic-capitals':'baltic','geo-capital-rivers':'danube','geo-blacksea':'sea-borders','geo-caspian':'sea-borders','geo-borders':'gulf-states',
 'islam-caliphs':'companions','islam-companions':'companions','islam-first-five':'quran-surahs','islam-quran-reciting':'qiraat','islam-quran-transmitters':'qiraat',
 'islam-tajweed-madd':'tajweed','islam-tajweed-nun':'tajweed','islam-tajweed-qalqala':'tajweed','islam-adhan-recitation':'tajweed','islam-decl':'tajweed',
 'science-alkali':'element-groups','science-alkaline':'element-groups','science-eye':'human-senses','science-ear':'human-senses',
 'animal-frogs':'amphibians','animal-amphibians':'amphibians','animal-whales':'marine-mammals','animal-emu-family':'flightless-birds',
 'space-planetary-rings':'solar-planets','space-apollo':'apollo','space-moon-landing':'lunar-missions','space-planet-dwarf':'asteroids',
 'food-breakfast':'breakfast','food-levant':'regional-foods','food-egypt':'regional-foods','food-eastasia':'regional-foods','food-maghreb':'regional-foods','uae-heritage-food':'regional-foods',
 'food-tropical':'fruit','food-dried':'fruit','food-hot-drink':'drinks','food-coffee':'drinks','food-tea':'drinks',
 'car-korea':'vehicle-brands','car-usa':'vehicle-brands','car-french':'vehicle-brands','car-china':'vehicle-brands','car-porsche':'vehicle-models','car-suv':'vehicle-models','car-pickup':'vehicle-models',
 'lang-interrogative':'grammar','lang-relative':'grammar','lang-demonstrative':'grammar','lang-articles':'grammar','lang-kana':'grammar','lang-nasikh':'grammar',
 'tech-imageformats':'file-formats','tech-audioformats':'file-formats','tech-videoformats':'file-formats','tech-operating':'software','tech-software':'software',
 'ent-string':'instruments','ent-wind':'instruments','ent-percussion':'instruments','ent-paint':'visual-art','ent-arttools':'visual-art','ent-sculpture':'visual-art',
 'life-hand-tool':'hand-tools','life-power-tool':'hand-tools','life-kitchen':'kitchen-tools','life-cooking-appliance':'kitchen-tools',
}
