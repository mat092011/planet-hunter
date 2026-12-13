// Explanations stay separate from the detector, model prompts, and sealed data.
window.CASE_NOTES = {
  "294671640": {
    nickname:"nastya_sunnygirl",type:"Open candidate",color:"amber",short:"43 visits, one repeatable dip and two viable explanations."
  },
  "400338615": {
    type:"Neighbor",color:"rose",short:"All 92 dips repeat, but a brighter neighbor dims more.",
    intro:"The combined rank was tenth of 5,067. Every measured TESS event was dimmer than its surroundings. A single Gaia observation suggested a different source.",
    question:"Can we test that prediction from the ground?",
    reasoning:"Before opening the ground measurements, we selected the original target and two nearby stars. The brighter neighbor, TIC 400338632, showed the largest decrease. Its catalog radius is over three times the target’s radius, so assigning the dip to the wrong star changes the interpretation.",
    evidenceTitle:"A prediction across telescopes",
    evidence:[
      ["01","Prioritize","Forecast ranked this signal 203rd, Filter fourth. Their combined rank was 10th. The combined base ranked it 973rd and the combined trees ranked it 11th."],
      ["02","Check earlier observations","The original aperture dimmed in 26 of 34 new windows. A separate extraction covering all nine visits found 92 positive dips in 92 windows. The initial image location was eight arcseconds from the target."],
      ["03","Identify a neighbor","In one usable Gaia exposure, the brighter neighbor dimmed by about 0.8%. Its position is 10.7 arcseconds from the target. We kept both these stars and a third star in the ground test."],
      ["04","Compare on the same nights","In 134 simultaneous ZTF exposures over 68 nights the neighbor lost 1.22% on average. The target lost 0.21%. The third star gave no clear decrease. The difference is small halfway through the cycle."]
    ],
    photometry:"The 2.17-day timing repeats. The light is blended in TESS. Compare the matched nights below to see which star dims.",
    links:[["Target","https://exofop.ipac.caltech.edu/tess/target.php?id=400338615"],["Neighbor","https://exofop.ipac.caltech.edu/tess/target.php?id=400338632"],["ZTF data","https://irsa.ipac.caltech.edu/Missions/ztf.html"]]
  },
  "395691612": {
    type:"Wrong period",color:"rose",short:"A top-four ranking hid two different eclipse depths.",
    intro:"An apparent dip every 14.2 hours led to a much longer interval between eclipses. Two telescopes caught the same pattern.",
    question:"Does the star dim every third time?",
    reasoning:"Yes. Grouping by three isolates 125 deep events. Splitting them again reveals two different depths in TESS. Eclipses of two stars could alternate over a 3.54-day orbit. Further observations would be needed to establish that orbit.",
    evidenceTitle:"Three clocks in one signal",
    evidence:[
      ["01","Review the original result","The combined rank was fourth of 5,067. The signal was also first by strength. Both the flux and the raw aperture tests passed at 0.59063 days."],
      ["02","Choose 3×","Across ten TESS visits, all 125 windows in the third group showed a dip. The other 247 had an average loss near zero. Deep events recur about every 1.77 days."],
      ["03","Choose 6×","The third and sixth groups differ. One loses about 26.6 electrons per second, the other 22.6. A second eclipse is one explanation."],
      ["04","Test another telescope","ZTF recorded 135 points in the predicted deep group. The average loss there was about 6%. The other groups stayed near their usual level. The color comparison below includes all groups at the original timing."]
    ],
    photometry:"The chart keeps the originally tested period. Compare the threefold and sixfold groupings below.",
    links:[["Target","https://exofop.ipac.caltech.edu/tess/target.php?id=395691612"],["ZTF data","https://irsa.ipac.caltech.edu/Missions/ztf.html"]]
  },
  "468406500": {
    type:"Neighbor",color:"rose",short:"Every window dimmed. A second telescope points to another star.",
    intro:"All 54 windows in the TESS images showed a loss of light. Two stars share the aperture. Ground observations separate them.",
    question:"Which star really dims?",
    reasoning:"TIC 468406514, about 8.5 arcseconds away, shows the stronger signal. The original target stays nearly flat in the same exposures. A planet radius calculated for the original star would be misleading.",
    evidenceTitle:"Trace the missing light",
    evidence:[
      ["01","Rank a strong signal","The two trained models put this signal 17th of 5,433. The same ranking with the original model put it 5,228th. The combined tree models placed it 25th."],
      ["02","Recover the dip","In another TESS visit a simple aperture found six dips in six windows. A second extraction combining all visits gave 54 in 54. An aperture still collects light from both stars."],
      ["03","Separate the sources","Compare 55 paired ZTF exposures on 41 nights. The neighbor lost 1.32% of its light on average, the target 0.03%. The neighbor dimmed more on 35 nights. Half a cycle away its mean loss is close to zero."],
      ["04","Cross-check with Gaia","Broadband Gaia observations also favor the neighbor. We checked its ground measurements after seeing the target and the Gaia evidence. This rules against assigning the dip to the original star. It leaves the nature of the companion open."]
    ],
    photometry:"The neighbor is about 0.4 TESS pixels away. The independent location check is below the event chart.",
    links:[["Original star","https://exofop.ipac.caltech.edu/tess/target.php?id=468406500"],["Neighbor","https://exofop.ipac.caltech.edu/tess/target.php?id=468406514"],["ZTF data","https://irsa.ipac.caltech.edu/Missions/ztf.html"]]
  },
  "427388960": {
    type:"Color mismatch",color:"rose",short:"A top-ranked dip looks much deeper in blue light.",
    intro:"This dip ranked second in its batch. Blue and red measurements show why a good ranking can still point to a stellar eclipse.",
    question:"Does color change the story?",
    reasoning:"The star loses about 13% in the bluer ZTF band and 4.5% in the redder one. A simple planet crossing one uniform star does not explain that difference. A hot source disappearing behind a cooler star could.",
    evidenceTitle:"A high rank with a warning",
    evidence:[
      ["01","Prioritize","The combined model rank was 2 of 5,628, compared with 3,339 for the base model and 25 for trees. Signal strength ranked ninth."],
      ["02","Check new images","The original aperture measured 50 positive losses in 63 additional windows. A second reduction found 244 in 247 windows across nine visits."],
      ["03","Split the light","ZTF recorded positive mean loss on all 50 sampled nights. The bluer band averaged 12.93% over 28 nights. The redder band averaged 4.53% over 23 nights. The bands cover different parts of the event."],
      ["04","Look for other explanations","Gaia also saw deeper dips in blue. Its rotation catalog lists a nearby 0.71679-day period. Activity and eclipsing stars need to be considered. We have no validated stellar model or planet here."]
    ],
    photometry:"The initial period of 0.71688 days lies close to a cataloged stellar rotation signal.",
    links:[["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=427388960"],["Gaia archive","https://gea.esac.esa.int/archive/"],["ZTF data","https://irsa.ipac.caltech.edu/Missions/ztf.html"]]
  },
  "195726418": {
    type:"Open signal",color:"amber",short:"18 repeated dips, but little independent coverage.",
    intro:"A small red star shows a deep dip about every 10.37 days. Another TESS visit caught it twice. What can we infer from 18 events?",
    question:"How strong is the evidence?",
    reasoning:"A dark object with a radius about 6.3 times Earth’s fits if the red dwarf is the host. A close stellar eclipse or light from a faint neighbor remains possible. Only two ground-based nights cover this timing.",
    evidenceTitle:"A longer-period lead",
    evidence:[
      ["01","Rank two different questions","Filter ranked the profile 15th of 5,433. Forecast ranked it 2,079th. Their combined rank was 81, compared with 1,283 for the original model and 166 for trees."],
      ["02","Look further back","The original TESS aperture found 15 dips in 16 windows and two more in an older visit. The older pair alone gives a noisy result. A separate set of pixel weights gives a positive loss in all 18 windows."],
      ["03","Check the timing","The circular fit gives 10.36698 days with a dip lasting 1.83 hours. Small changes in the period move an early Gaia measurement from inside the predicted event to its edge."],
      ["04","Test another telescope","The original clock places four ground exposures on two nights in the event window. They give no clear detection. Two catalog neighbors lie within 11 arcseconds and the field is crowded."]
    ],
    photometry:"The TESS location estimate is consistent with the red dwarf. The faint neighbor about six arcseconds away warrants resolved follow-up.",
    links:[["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=195726418"],["Gaia archive","https://gea.esac.esa.int/archive/"],["ZTF data","https://irsa.ipac.caltech.edu/Missions/ztf.html"]]
  },
  "459904865": {
    type:"Multiple system",color:"amber",short:"209 dips on a star with a separate Gaia orbit.",
    intro:"A 1.395-day eclipse repeats in three surveys. Gaia also reports a much longer astrometric orbit in the same system.",
    question:"Why withhold a classification?",
    reasoning:"The short dip could come from a grazing eclipse. Gaia’s 193-day orbit makes a single isolated host unlikely. We cannot assign a mass or identify the eclipsing body from this profile.",
    evidenceTitle:"Strong timing, uncertain source",
    evidence:[
      ["01","Find the signal","Filter ranked this sixth and the combined models eighth of 5,433. Combined base GPT-OSS ranked it 1,529th. Trees ranked it first."],
      ["02","Test older visits","All 53 additional events dimmed with the original aperture rule. The sky-canceling extraction found 209 positive losses out of 209."],
      ["03","Check other surveys","Four Gaia broadband events favor the target over a nearby star, although their strict quality flags limit the inference. ZTF measured 1.41% mean loss across 39 nights."],
      ["04","Check the catalog","Gaia DR3 reports an astrometric period of 193.54 days. DR4 gives 192.75 days. These are different from the eclipse period. A multiple-star system could give both."]
    ],
    photometry:"The star has a known astrometric orbit. The short eclipse has a different period.",
    links:[["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=459904865"],["Gaia archive","https://gea.esac.esa.int/archive/"],["ZTF data","https://irsa.ipac.caltech.edu/Missions/ztf.html"]]
  },
  "269849102": {
    type:"Grazing signal", color:"amber", short:"Three Gaia visits caught a dip. All three are odd cycles.",
    intro:"A deep, short dip repeats every 3.36 days. Three observations from a second telescope help check the timing. Which explanation survives?",
    question:"Planet or eclipsing stars?",
    reasoning:"Both fit. An object crossing the edge of a star blocks less light than a central transit. A much larger body can make the same dip. The data cannot tell us its mass.",
    evidenceTitle:"Independent checks",
    evidence:[
      ["01","Find the signal","Forecast placed this 2,026th among 4,948. Base GPT-OSS ranked it 474th. The physical checks recovered a strong signal far down the model list."],
      ["02","Open five older visits","Five of seven additional sectors had usable images. A simple aperture gave 32 positive losses in 36 events. A separate extraction at the original follow-up clock found 95 positive losses in 95 events across all 13 visits."],
      ["03","Test the source","Fitting a telescope response to 83 clean events gives a 1.69% loss. The data favor the target over the bright known neighbor. A closer, unresolved source remains possible."],
      ["04","Compare Gaia","Three usable Gaia G observations covered predicted transits. Only one survives the strict quality cuts. All three fell on odd cycles, so a pair with twice the period is still possible."],
      ["05","Try an eclipse","A small dark companion, two grazing stars or the disappearance of a dim stellar companion all fit. The parity evidence changes across reductions. No planet confirmation follows."]
    ],
    photometry:"A bright neighbor lies within one TESS pixel. Independent measurements favor the catalog target’s location.",
    links:[["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=269849102"],["ESA Gaia","https://gea.esac.esa.int/archive/"],["Rotation study","https://zenodo.org/records/19917941"]]
  },
  "275578357": {
    type:"Period corrected", color:"rose", short:"A false period passes two checks. Every third event reveals why.",
    intro:"The initial search reported 8.69 days. Older images also dimmed on average. Splitting the predictions into three groups reveals a 26.06-day eclipse.",
    question:"Why did 8.69 days pass?",
    reasoning:"A single deep eclipse in every three windows can give a large average. Filter put this seventh among 6,755 candidates, ahead of the base model’s 3,129th. A high rank cannot validate an orbital period.",
    evidenceTitle:"Follow the error",
    evidence:[
      ["01","Reproduce the mistake","The top plot uses the original short period throughout. Both panels show an apparent dimming. An independent aperture check also found positive mean loss in all eight usable extra visits."],
      ["02","Count every third event","At the longer period, all 29 windows dimmed. The other 64 short-period windows average only 0.09 electrons per second of loss. The best group averages 12.75."],
      ["03","Check a different observatory","The ground-based Zwicky Transient Facility observed four predicted eclipses. One red-band measurement near the center dimmed by 6.8%. A separate secondary signal remains inconclusive."],
      ["04","Test an alternative","A roughly 7% peak on the revised timing is consistent with a smaller star on an eccentric orbit. The simple circular fit gives a poor profile. Treat this signal as a possible stellar eclipse."]
    ],
    photometry:"At the original short period many windows have no eclipse. A fit to all the images at the corrected timing favors the target’s neighborhood.",
    links:[["TESS archive","https://archive.stsci.edu/missions-and-data/tess"],["ZTF data","https://irsa.ipac.caltech.edu/Missions/ztf.html"]]
  },
  "258875279": {
    type:"Grazing signal", color:"amber", short:"A high model rank and an unresolved stellar alternative.",
    intro:"A 4.67-day signal ranked third in a search of 6,755 profiles. The same timing also works in observations withheld from the detector.",
    question:"How much did training help?",
    reasoning:"Filter moved the signal from 3,885th to third. ExtraTrees also ranked it third. Combining Filter with Forecast placed it 11th, compared with 4,878th for the two base scores.",
    evidenceTitle:"Separate signal from source",
    evidence:[
      ["01","Check new visits","Twelve of 14 unused TESS sectors yielded clean stamps. A plain 2.25-pixel aperture showed an average loss in 11 of those 12 visits."],
      ["02","Remeasure every image","A sky-subtracted extraction gave 203 positive losses in 209 windows. Modulo three, all three groups dim. A separate telescope-response fit favors the target over its neighbor 12.7 arcseconds away."],
      ["03","Compare ground data","ZTF recorded 38 clean points on 25 nights near the predicted dips. Mean loss was 7.3 ± 3.0 parts per thousand. The neighbor showed no comparable mean dip. The result is suggestive."],
      ["04","Challenge the planet fit","Several grazing silhouettes fit almost equally well. A low-mass star and a stellar occultation can mimic this shape. Stellar rotation has also been reported in this field."]
    ],
    photometry:"Aperture photometry blends the target with at least two other sources. Individual stamps can be noisy.",
    links:[["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=258875279"],["ZTF data","https://irsa.ipac.caltech.edu/Missions/ztf.html"],["Rotation study","https://zenodo.org/records/19917941"]]
  },
  "372911691": {
    type:"Rediscovery", color:"blue", short:"Filter ranked a known signal first out of 6,947.",
    intro:"The injection-trained model selected this as its strongest signal in a batch of 10,000 stars. It had already appeared in MIT’s delivered signal records.",
    question:"Can simulated training transfer?",
    reasoning:"For this target, Filter ranks first of 6,947. Base GPT-OSS ranks 4,353rd, signal strength 712th and ExtraTrees second. One example cannot measure generalization, so the model tests also include an archive-wide comparison.",
    evidenceTitle:"A useful recovery",
    evidence:[
      ["01","Find a shallow dip","Fourteen visits suggested a loss of about 130 parts per million at a period of 1.32563 days."],
      ["02","Keep the timing","Eight separate visits gave about 160 parts per million in the same windows. Additional visits also favored a dip."],
      ["03","Look for a prior record","MIT’s public delivered signals already contain this period. Recognition of an earlier signal is useful for evaluation. It rules out a claim of priority here."]
    ],
    photometry:"These stamps show a single TESS sector. The position check used multiple visits.",
    links:[["MIT signal history","https://tev.mit.edu/api/delivered-signals/?tic_id=372911691&page_size=80"],["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=372911691"]]
  },
  "279573816": {
    type:"Neighbor", color:"rose", short:"A real dip assigned to the wrong star.",
    intro:"The 2.98-day dip is repeatable. Measuring where light disappears points to another star in the same telescope aperture.",
    question:"What went wrong?",
    reasoning:"The search measured blended light. A fainter star, TIC 279573822, lies about 25 arcseconds away. A deep eclipse there can appear shallow in the brighter star’s aperture.",
    evidenceTitle:"Follow the missing light",
    evidence:[
      ["01","Select the clock","Forecast and Scout together ranked this signal 52nd of 6,132. In 31 of 36 reserved windows the brightness fell."],
      ["02","Recenter the aperture","All 12 usable extra visits near the neighbor showed mean dimming, with 69 positive events out of 78. A full measurement across 31 visits gave 243 of 268."],
      ["03","Compare the alternatives","The implied dip on the fainter source is about 2.5%. A small stellar companion can explain it. MIT’s public records already contain the period on the original target."]
    ],
    photometry:"The ring marks TIC 279573816. The combined analysis favors a source outside that ring. A single sector cannot settle the host.",
    links:[["MIT signal history","https://tev.mit.edu/api/delivered-signals/?tic_id=279573816&page_size=80"],["Neighbor record","https://exofop.ipac.caltech.edu/tess/target.php?id=279573822"]]
  },
  "147605393": {
    type:"Rediscovery", color:"blue", short:"HD 82992 and two more dips a year apart.",
    intro:"Four discovery visits and two reserved visits contain a shallow 14.56-day signal in two-minute TESS data. Two additional predicted dips also appear.",
    question:"Why keep an earlier report?",
    reasoning:"This case tests long-period recovery. The signal already appeared in MIT’s records. Even a shallow, repeating dip on a bright target could come from a nearby, fainter source.",
    evidenceTitle:"Extend the timing baseline",
    evidence:[
      ["01","Rank and detect","The combined rank was 147th of 1,288. Every one of eight initial and four reserved windows dimmed."],
      ["02","Test two more dates","The timing was saved before opening two further visits. Both showed a dip, separated by 26 cycles or approximately 379 days."],
      ["03","Use a different aperture","A wider full-frame measurement gave 13 of 14 positive losses and about 180 parts per million on average. A companion lies about 3.5 arcseconds away. The host remains uncertain."]
    ],
    links:[["MIT signal history","https://tev.mit.edu/api/delivered-signals/?tic_id=147605393&page_size=80"],["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=147605393"]]
  },
  "178870190": {
    type:"Open lead", color:"amber", short:"Nine dips in a pair of stars",
    intro:"Every 9.898 days, a pair of stars appears to dim. All nine usable events are visible in the images. A planet and a blended eclipse remain possible.",
    question:"Which star dimmed?",
    reasoning:"Two stars share one TESS pixel. The telescope sees their combined light. Measuring the images directly gives a smaller dip than the catalog correction suggests. Neither measurement identifies the host.",
    evidence:[
      ["01","First detection","The initial 9.8933-day prediction missed in older data. A separate period search in those visits found a 9.8842-day signal. Fitting the four visits together gave the clock shown here."],
      ["02","Model contribution","Among 362 measured profiles Scout moved this signal from 230th to 79th. ExtraTrees ranked it 25th. Two profiles passed every screening rule. A separate model for repeat prediction ranked it 1,504th of 3,778. There was no evidence-reader estimate."],
      ["03","Measure the images","The Quick-Look Pipeline (QLP) uses a catalog magnitude when correcting for nearby stars. Direct measurements through a 2.1-pixel aperture give 591 ± 68 ppm. Removing the deepest event leaves 561 ppm. Both reductions use the same exposures."],
      ["04","Test an eclipse","The opposite phase gives 29 ± 55 ppm. Only two of the nine dips came on odd cycles. Alternating eclipses are hard to rule out. A simulated unresolved binary can mimic this shape."],
      ["05","Check earlier reports","The catalog and publication checks found no matching report at this position. Search coverage has gaps. A previously unknown planet has not been established."]
    ],
    evidenceTitle:"How the signal survived review",photometry:"The Gaia sources are 1.11 arcseconds apart, about 5% of a pixel. The outlined position contains both.",
    links:[["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=178870190"],["QLP method","https://arxiv.org/abs/2011.06459"],["Wide binaries","https://arxiv.org/abs/2101.05282"],["TESS sector 113","https://tess.mit.edu/observations/sector-113/"]]
  },
  "148273987": {
    type: "Rediscovery", color: "blue", short:"A prior detection passes a new test",
    intro:"MIT recorded a 3.84-day signal in 2025. Our independent prediction covered six windows in a new TESS sector. Five dimmed.",
    question:"Is the faint dip real?",
    reasoning:"Visual inspection prompted this follow-up. Scout moved it from 158th to 64th of 183 repeats. The evidence model withheld a radius because the combined dip was weak.",
    evidence:[
      ["01","First detection","The two discovery sectors showed 13 positive dips. The first fixed test in older observations failed. One earlier season independently recovered a close period."],
      ["02","Seven-sector fit","Refitting all seven visits gave a 303 ± 43 ppm trapezoid. Several choices were made after seeing the data. A large period search can turn noise into convincing patterns."],
      ["03","Newer data","The 3.84461111-day prediction was locked before opening sector 109. Six windows yielded 339 ± 133 ppm. Omitting the deepest event leaves a 270 ppm estimate. The fixed box gives 230 ± 95 ppm."],
      ["04","What could explain it?","Image tests disfavor three catalogued neighbors. Two hypothetical unresolved binaries still fit the shape. A later check of MIT’s event archive found a match at 3.844598 days. A velocity fit has the opposite sign to the circular primary transit prediction."],
      ["05","What would help?","Resolve nearby sources during a predicted event and obtain independent high-precision photometry. A transit fit on this star suggests roughly 1.5 Earth radii under a planetary interpretation. No mass was measured."]
    ],
    evidenceTitle:"Follow-up record",photometry:"Sky positions and orbital timing remain under review. The detector map alone cannot identify the dimming source.",
    links:[["MIT detection","https://tev.mit.edu/api/delivered-signals/?tic_id=148273987&page_size=80"],["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=148273987"],["Earlier period search","https://zenodo.org/records/23680662"],["Rotation study","https://vizier.cfa.harvard.edu/viz-bin/VizieR-3?-source=J/ApJS/276/57/table5&TIC=148273987"]]
  },
  "82452140": {
    type:"Rediscovery",color:"blue",short:"Scout’s first pick of 701",
    intro:"After masking a known 31.7-day signal around TOI-2289, the trained model ranked a second 14.68-day signal first. It had already been reported.",
    question:"What did the model find?",
    reasoning:"Scout ranked this signal 1st of 701. The original model ranked it 378th. A tree classifier ranked it 4th and signal strength put it 93rd. Three previously unseen events supported the prediction.",
    evidence:[
      ["01","Mask the known clock","Remove predicted events of the catalogued signal. A search of the remaining light found six dips with a weighted depth of 440 ± 60 ppm."],
      ["02","Seal the ranking","Both the search times and the model order were frozen before the checks in sectors 78 and 79. All three measured events dimmed, with a combined depth of 518 ± 91 ppm."],
      ["03","Find the source","The target is favored over a star 12.6 arcseconds away. Nine measured windows agree with loss at the target. An unresolved blend remains possible."],
      ["04","Check priority","An earlier public Eumemic record has a period within 0.43 seconds and a center within five minutes. This is a useful recovery of an existing candidate. The model found one fixed repeat in its first 20 and signal strength found three."]
    ],
    evidenceTitle:"Companion search",photometry:"The known signal was masked before folding. The displayed check uses the period and epoch of the additional signal.",
    links:[["Public catalog","https://doi.org/10.5281/zenodo.24033273"],["Source rows","https://github.com/eumemic/exoplanets/blob/e2eee928fd621f75c1621f6b4206d34bb222ae59/results_public/vetted_signals_toi_hosts.csv.gz"],["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=82452140"]]
  },
  "demo6": {
    type:"Known planet",color:"mint",short:"A confirmed planet tests the veto",
    intro:"A large dip arrives on schedule. A conservative check on the star’s apparent position still vetoed this confirmed planet.",
    question:"Why did the system abstain?",
    reasoning:"The reader follows the supplied observation notes. A position shift in Q5 triggered a warning. Both the explicit rule and the tuned reader withheld a radius, an unnecessary rejection in this case.",
    evidence:[
      ["01","Detect in quarter 5","The period search found a clock of 3.23467 days without the published period. The depth was nearly 1%."],
      ["02","Verify in quarter 12","All 22 measured events dimmed on the predicted clock. The two quarters show similar depths and an independent period search agrees."],
      ["03","Inspect the veto","The position shift was only 0.00027 detector pixels. Its statistical significance triggered a conservative veto. This is a real cost of making the screen cautious."]
    ],
    evidenceTitle:"Known positive",links:[["NASA catalog","https://exoplanetarchive.ipac.caltech.edu/overview/Kepler-6%20b"]]
  },
  "demo1658": {
    type:"Reclassified",color:"rose",short:"When a planet verdict changes",
    intro:"A signal once attributed to a hot Jupiter was later explained by a stellar pair. A period measured from a light curve cannot settle the host’s identity.",
    question:"Can the model revise a claim?",
    reasoning:"The model saw a reconstructed note summarizing the published correction. It withheld the radius but kept a withdrawn period in the original order. Reversing the notes changed its answer to the expected withdrawal.",
    evidence:[
      ["01","The historical interpretation","The 2019 study treated the roughly 3.85-day signal as a hot Jupiter. That period is easily detectable in Kepler quarter 5."],
      ["02","An accumulated timing error","Propagating the quarter 5 clock into quarter 12 shifts the prediction. The signed depth even changes sign. Searching the later observations independently gives 3.84942 days."],
      ["03","Evidence changes","The later spectroscopy identifies a stellar explanation. NASA noted the change in January 2026. A historical catalog snapshot can still carry the earlier classification."],
      ["04","Separate the tests","This hand-picked demonstration never contributed to the 80-star ranking score. Its difficult withdrawal case illustrates the model’s sensitivity to the order of evidence."]
    ],
    evidenceTitle:"Evidence timeline",links:[["2019 study","https://arxiv.org/abs/1903.01591"],["Later spectroscopy","https://doi.org/10.3847/PSJ/ae21db"],["NASA updates","https://exoplanetarchive.ipac.caltech.edu/docs/exonews_archive.html"]]
  },
  "237097409": {
    type:"Blend risk",color:"rose",short:"Eighteen sectors, a close neighbor",
    intro:"The dip lasts only minutes and repeats every 9.73 hours. It survived a long check. The source remains unresolved.",
    question:"Is this a grazing eclipse?",
    reasoning:"The evidence reader kept the signal after the preliminary tests. Scout assigned it low priority. A neighbor only 1.26 arcseconds away could be an eclipsing system.",
    evidence:[
      ["01","Short clock","A 0.405267-day period was fixed from eight visits. The display uses the original clock rather than the later fit."],
      ["02","Repeated loss","All 18 additional sectors gave positive mean loss. Of 947 individual windows, 677 dimmed. The combined depth was 5,691 ± 311 ppm."],
      ["03","Ambiguity","A grazing transit and blended stellar eclipses can mimic this shape. Timing offsets in some source products also complicate fits to such short events. Resolve the pair before assigning a planet radius."]
    ],
    evidenceTitle:"Crowded aperture",photometry:"A TESS pixel spans about 21 arcseconds, much wider than this 1.26-arcsecond pair.",
    links:[["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=237097409"],["QLP release notes","https://tess.mit.edu/qlp/"]]
  },
  "40410922":{
    type:"Likely stellar",color:"rose",short:"A convincing repeat in a crowded field",
    intro:"All 34 additional visits show a dip. The crowded field and a possible secondary eclipse make a stellar explanation plausible.",
    question:"Can repetition be misleading?",
    reasoning:"The preliminary evidence screen kept this signal. The separate Scout gave it low priority. Fainter stars in the same TESS pixel can reproduce a shallow transit if they undergo a deep eclipse.",
    evidence:[
      ["01","A stable clock","The first eight visits predicted a dip every 1.282494 days. The reserved observations show 548 ± 35 ppm of loss compared with 526 ppm originally."],
      ["02","Another dip","The check shows a secondary feature at roughly 3.7 times its estimated noise. The longer duration in a later fit adds to the concern."],
      ["03","Source confusion","A 0.39-arcsecond pair and another faint neighboring star share the light. The data do not establish which object eclipses. A high angular resolution measurement is needed."],
      ["04","Earlier report","MIT’s public event list already contains a 1.282476-day signal on this target and a 1.282479-day signal on TIC 40410883. This period was already recorded."]
    ],
    evidenceTitle:"False-positive checks",photometry:"The surrounding stars blend at the TESS detector scale. The mean image shows the crowding, without establishing the host.",
    links:[["MIT event list","https://tev.mit.edu/api/delivered-signals/?tic_id=40410922&page_size=80"],["Nearby star","https://tev.mit.edu/api/delivered-signals/?tic_id=40410883&page_size=80"],["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=40410922"]]
  }
};
