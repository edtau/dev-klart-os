# Färgteman efter hur man mår

Inställningar → Skrivbord → Färgtema är en lista med alla paletter: KLART, de moderna Grafit,
Pastell, Skymning och Skog, Nordljus, temana efter hur man mår, och C64 och Amiga. Temana efter hur
man mår är gjorda för att motverka en jobbig känsla eller ett tillstånd, och känslan står bredvid namnet
i listan. Sök hittar listan på en känsla, till exempel stress eller sömn.
Färgerna finns i `desktop/palette.py` (`THEMES`, `MOODS`), och `tests/test_palette.py` kontrollerar
både WCAG AA och att temana håller sig till det som står här.

## Vad forskningen säger

- **Ljushet och färgstyrka betyder mer än färgtonen.** I Valdez och Mehrabians studie (1994) hade
  ljushet och mättnad starka, stabila effekter. Ljusare upplevdes som behagligare, och starkare färg
  gav mer upphetsning (arousal). Blått, blågrönt och grönt var bland de behagligaste tonerna.
- **Starka, ljusa färger höjer arousal, rött mest.** Wilms och Oberfeld (2018) varierade ton,
  mättnad och ljushet var för sig. Mättade och ljusa färger gav högre arousal, och arousal steg från
  blått och grönt till rött. Rött förknippas med ilska i de flesta länder (Jonauskaite m.fl. 2020,
  30 länder).
- **Rött för fokus håller inte.** Mehta och Zhu (2009) fann att rött hjälpte detaljuppgifter och
  blått kreativa uppgifter, men en direkt replikering misslyckades (Steele 2014). En metaanalys av 67
  effekter fann bara begränsat stöd för att rött påverkar tankeförmåga, och de första studierna hade
  mycket större effekter än de senare (Gnambs 2020). Inte heller ”lugnande” Baker-Miller-rosa eller
  väggfärg påverkade prestation eller känsloläge (von Castell m.fl. 2018).
- **Grönt och kreativitet: osäkert.** En kort glimt av grönt gav mer kreativa svar (Lichtenfeld
  m.fl. 2012), men grön vägg i ett arbetsrum gjorde ingen skillnad (Lichtenfeld m.fl. 2018).
- **Blått och natur efter stress.** Blått ljus kortade tiden att slappna av efter stress jämfört med
  vitt (Minguillon m.fl. 2017), men studien var liten (12 personer) och skillnaden försvann efter
  3,5–5 minuter. Naturbilder gav bättre återhämtning i det parasympatiska nervsystemet efter stress än
  bilder av stad (Brown m.fl. 2013), och gröna naturbilder återställde mer än svartvita (Michels m.fl.
  2021).
- **Ljust uppfattas som gott.** Människor tar automatiskt ljust för gott och mörkt för dåligt (Meier,
  Robinson och Clore 2004), vilket en stor replikering bekräftade (Meier m.fl. 2015).
- **Mörk text på ljus bakgrund läses bättre.** Det kallas ”positive polarity advantage” och beror
  troligen på att den ljusa skärmen gör pupillen mindre och bilden skarpare (Piepenbrock m.fl. 2014).
- **Hård kontrast och stark färg tröttar en del.** Visuellt obehag kommer av hög kontrast, randiga
  mönster och stark färg, och vissa är mycket känsligare än andra (Monger, Wilkins och Allen 2015).
- **Kvällen: skärmens blå ljus och ljusstyrka.** Det som avgör är den melanopiska ljusmängden som når
  ögat. Mer av den gav längre insomning och mindre melatonin (Schöllhorn m.fl. 2023). Night Shift på
  iPad minskade inte melatoninhämningen nämnvärt när ljusstyrkan var oförändrad (Nagare m.fl. 2019),
  så ljusstyrkan spelar lika stor roll som färgen.

Effekterna är små, mätta mest i labb och under kort tid. Därför står det i Inställningar att man ska
välja det som känns bra. Temana ersätter inte vård.

## Temana

| Tema | För | Hur | Varför |
|---|---|---|---|
| Lugn | Stress och oro | Blek salvia och dimma, låg mättnad, inget alarmrött | Låg mättnad och gröna toner ger låg arousal; natur och grönt efter stress |
| Dämpat | När det blir för mycket | Varmgrått, nästan ingen färg, ungefär halva kontrasten (över AA) | Hård kontrast och stark färg tröttar; mättnad höjer arousal; rött lämnas ute |
| Ljusning | Grå, tunga dagar | Ljus, varmvit yta, himmelsblått och friskt grönt | Ljusare är behagligare; blått och grönt är de behagligaste tonerna |
| Pigg | Trött mitt på dagen | Kallt vitt, klart blått, skarp kontrast | Ljust, blåtonat ljus gör piggare. För dagen, inte kvällen |
| Fokus | När tankarna far iväg | Grått och en enda färg för det som behöver uppmärksamhet | Mörk text på ljust läses bäst; inget annat drar blicken. Inte rött |
| Ögonvila | Trötta ögon | Varmt papper och bläck, varken rent vitt eller svart | Lägre kontrast än KLART och mindre blått |
| Kvällsvila | Inför sömnen | Alltid mörkt, dämpad bärnstensfärgad text, nästan inget blått | Mindre blått och mindre ljus; tillsammans med Läsläge och lägre ljusstyrka |

Testerna kräver bland annat att inget av temana leder med rött, att Dämpat har mellan 4,5 och 10 i
kontrast och nästan ingen färg, att Kvällsvila inte har något blått och att Ljusning är ljust.

## Moderna teman

Grafit, Pastell, Skymning och Skog är gjorda för att se moderna och rena ut och vara lätta för ögonen
hela dagen. De bygger på fyra öppna färgsystem som många använder i dag, anpassade till KLART:s tolv
roller. Där originalets text var för ljus för WCAG AA har den gjorts mörkare.

- **Aldrig rent vitt eller svart.** Ren vit text på mörkt ser ut att blöda ut i bakgrunden, och
  Material Design rekommenderar en mörkgrå yta (#121212) i stället för svart. Ljus text på svart ger
  ett suddigt sken (halation) för många med astigmatism.
- **Kontrast mellan 7 och 15.** Minst 7:1 (WCAG AAA) för brödtext, men inte hårdare än KLART:s eget ljusa läge
  (14,6). KLART:s eget mörka läge har 11,8. APCA:s arbete pekar på ett tak för kontrasten i mörkt läge.
- **Dämpade färger i mörkt läge.** Mättade färger vibrerar mot mörk bakgrund, så accenterna är ljusa
  och avmättade.
- **En accentfärg.** Resten är gråskala med en ton, som i Radix Colors skalor.

| Tema | Efter | Ljust | Mörkt |
|---|---|---|---|
| Grafit | Radix Colors (slate, indigo) | Kall grafitgrå, en indigo | Nästan svart grafit, ljus indigo |
| Pastell | Catppuccin Latte och Mocha | Lavendelgrått, lila | Mörk mauve, pastellila |
| Skymning | Rosé Pine Dawn och Moon | Varmt rosa papper, tallblått | Dämpad violett kväll, lavendel |
| Skog | Everforest | Grädde, mossa och gran | Mjuk gråaktig grönska |

Testerna kräver att temana håller sig till det som står här: varken rent vitt eller svart, kontrasten
mellan 7 och 15, och en mörk yta som inte är mörkare än #121212.

Färgsystemen är fria (MIT): Radix Colors (WorkOS), Catppuccin, Rosé Pine och Everforest (sainnhe).

## Källor

- Valdez, P. & Mehrabian, A. (1994). Effects of color on emotions. *J Exp Psychol Gen* 123(4). https://pubmed.ncbi.nlm.nih.gov/7996122/
- Wilms, L. & Oberfeld, D. (2018). Color and emotion: effects of hue, saturation, and brightness. *Psychol Res* 82(5). https://pubmed.ncbi.nlm.nih.gov/28612080/
- Jonauskaite, D. m.fl. (2020). Universal patterns in color-emotion associations. *Psychological Science* 31(10). https://eprints.whiterose.ac.uk/169496/
- Mehta, R. & Zhu, R. (2009). Blue or red? *Science* 323. https://pubmed.ncbi.nlm.nih.gov/19197022/
- Steele, K. M. (2014). Failure to replicate the Mehta and Zhu (2009) color-priming effect. *Psychon Bull Rev*. https://link.springer.com/content/pdf/10.3758/s13423-013-0548-3.pdf
- Gnambs, T. (2020). Limited evidence for the effect of red color on cognitive performance: a meta-analysis. *Psychon Bull Rev* 27. https://pmc.ncbi.nlm.nih.gov/articles/PMC7704521/
- von Castell, C. m.fl. (2018). Cognitive performance and emotion are indifferent to ambient color. https://experimental.psychologie.uni-mainz.de/files/2024/06/2018voncastell-stelzmann.pdf
- Lichtenfeld, S. m.fl. (2012). Fertile green. *Pers Soc Psychol Bull* 38(6). https://pubmed.ncbi.nlm.nih.gov/22427383/
- Lichtenfeld, S. m.fl. (2018). Ambient green and creativity. *Creativity Research Journal* 30(3). https://dro.dur.ac.uk/25285
- Minguillon, J. m.fl. (2017). Blue lighting accelerates post-stress relaxation. *PLoS ONE* 12(10). https://pmc.ncbi.nlm.nih.gov/articles/PMC5648169/
- Brown, D. K., Barton, J. L. & Gladwell, V. F. (2013). Viewing nature scenes positively affects recovery of autonomic function. *Environ Sci Technol* 47(11). https://pmc.ncbi.nlm.nih.gov/articles/PMC3699874/
- Michels, N. m.fl. (2021). Green nature effect on stress response and stress eating. https://agris.fao.org/search/en/records/65df48b263b8185d9cac0cd3
- Meier, B. P., Robinson, M. D. & Clore, G. L. (2004). Why good guys wear white. *Psychological Science* 15. https://www.psychologicalscience.org/journals/psychological-science/j.0963-7214.2004.01502002.x/
- Meier, B. P., Fetterman, A. K. & Robinson, M. D. (2015). Black and white as valence cues: a large-scale replication. *Social Psychology* 46(3). https://repository.essex.ac.uk/15666/
- Piepenbrock, C. m.fl. (2014). Positive display polarity is advantageous. *Ergonomics*. https://informahealthcare.com/doi/abs/10.1080/00140139.2014.948496
- Monger, L. J., Wilkins, A. J. & Allen, P. M. (2015). Pattern glare: the effects of contrast and color. *Front Psychol* 6. https://pmc.ncbi.nlm.nih.gov/articles/PMC4621622/
- Schöllhorn, I. m.fl. (2023). Melanopic irradiance defines the impact of evening display light on sleep latency, melatonin and alertness. *Commun Biol* 6. https://pubmed.ncbi.nlm.nih.gov/36854795/
- Nagare, R., Plitnick, B. & Figueiro, M. G. (2019). Does the iPad Night Shift mode reduce melatonin suppression? https://pmc.ncbi.nlm.nih.gov/articles/PMC6561503/
- Material Design (2019). Dark theme. https://m2.material.io/design/color/dark-theme
- Google (2019). Design a dark theme with Material and Figma: om ren vit text som blöder. https://codelabs.developers.google.com/codelabs/design-material-darktheme
- Level Access. Accessibility for people with astigmatism (halation). https://www.levelaccess.com/blog/accessibility-for-people-with-astigmatism/
- Myndex, SAPC-APCA: diskussion om högsta kontrast i mörkt läge. https://www.github.com/Myndex/SAPC-APCA/discussions/111
- Radix Colors. https://www.radix-ui.com/colors
- Catppuccin. https://github.com/catppuccin/catppuccin
- Rosé Pine. https://rosepinetheme.com
- Everforest. https://github.com/sainnhe/everforest
