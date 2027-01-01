# KLART LUFT – designsystem

Eddies designsystem för KLART OS. Allt nytt gränssnitt ska följa det. Stäms av i CHECKLIST.

```text
KLART OS — DESIGN SYSTEM
KLART LUFT

Create a unified, timeless and minimalist desktop interface
for KLART OS, a lightweight Linux operating system.

The design philosophy combines Scandinavian functionalism,
Japanese minimalism and the atmosphere of Nordic nature.

The interface should feel quiet, spacious, intelligent,
natural and effortless to use.

CORE PRINCIPLES

Less is more.
Every visible element must serve a purpose.
Remove unnecessary visual information.
Prioritize readability, concentration and functionality.
Let empty space create structure.

MATERIALS AND TRANSPARENCY

Use subtle frosted glass surfaces with soft translucency.

Allow the desktop wallpaper's colours and natural light
to gently influence the appearance of windows.

Background details should be softly diffused.
Text and controls from underlying windows must remain
unreadable through the active window.

Use transparency selectively according to the purpose
of each surface.

Maintain fully opaque text, controls and essential content.

Avoid glossy glass, reflections, artificial highlights,
plastic materials and exaggerated glassmorphism.

The result should resemble softly frosted architectural
glass illuminated by natural daylight.

In KLART (palette.GLASS): the window surface is 88 % opaque
in light mode and 86 % in dark mode, reading surfaces 96 %,
buttons and fields 92 %. That keeps WCAG AA (4.5:1 for text,
3:1 for symbols) over a black or a white backdrop. The blur
covers the window's own area only; tests check both.

WINDOW DESIGN

Use clean, lightweight window frames.
Subtle borders and very soft shadows.
Small, restrained corner radii.
Simple monochrome window controls aligned to the right.

No macOS traffic-light buttons.
No macOS folder icons.
No floating dock.
No decorative title bars.
No excessive rounded corners.
No unnecessary toolbars.

TYPOGRAPHY

Use Inter for interface typography.
Use JetBrains Mono for code and terminal content.

Use regular and medium font weights.
Create hierarchy through spacing, size and contrast.

Prefer descriptive text over icons.
Use short, clear Swedish labels.

ICONS

Avoid icons whenever text provides sufficient information.

When icons are necessary, use thin monochrome symbols
that follow the current text colour.

Avoid colourful application icons, oversized symbols,
decorative illustrations and unnecessary badges.

Images are permitted when they represent actual content,
such as photographs, game covers and document previews.

COLOUR PALETTE

Use colours inspired by Nordic landscapes.

Mist white.
Soft stone grey.
Muted blue-grey.
Deep charcoal.
Desaturated pine green.
Cold lake blue.

Use a single restrained accent colour for selections,
keyboard focus and active controls.

Reserve stronger colours for important warnings and errors.

Avoid neon colours, vibrant gradients and excessive
colour differentiation.

LAYOUT

Use consistent alignment and generous spacing.
Create structure through whitespace and subtle separators.

Prefer continuous surfaces, simple lists and typography
over collections of cards and bordered containers.

Avoid nested panels, excessive visual layers,
pill-shaped buttons, dashboard clutter and promotional
banners.

INTERACTION

Interactions must feel immediate and predictable.

Use subtle transitions lasting approximately 100–180 ms.
Avoid bouncing, zooming and decorative animations.

Support complete keyboard navigation.
Keep frequently used actions easily accessible.

APPLICATION CONSISTENCY

Apply the same visual language throughout:

Desktop
File Explorer
Settings
Search
Application Store
Code Editor
Terminal
Notes
AI Assistant
Office applications
Media applications
Game library
System dialogs

Each application should feel like a natural extension
of the operating system.

CONTENT AND READABILITY

Use more opaque surfaces for reading, writing,
programming and detailed work.

Keep photographs, video, documents and creative content
colour accurate and unaffected by transparency.

Never sacrifice readability for visual effects.

PERFORMANCE

The interface must remain lightweight and responsive
on older computers and integrated graphics.

Provide an efficient alternative when real-time
background blur is unavailable or expensive.

Support reduced transparency, reduced motion and
fully opaque accessibility modes.

LIGHT AND DARK MODES

Light mode should resemble a misty Nordic morning.

Dark mode should resemble a quiet Scandinavian evening
with deep blue-grey surfaces and comfortable contrast.

Both modes must share the same structure, proportions
and visual identity.

FINAL DESIGN RULE

Before adding any visual element, ask whether the
interface would remain understandable without it.

If the answer is yes, remove it.

The operating system should gradually disappear
from the user's attention, allowing the content
and the task to become the focus.
```

## KLART LUGNT – färre linjer och knappar

Eddies regel från december 2026: så få knappar som möjligt, och så få linjer som möjligt, eftersom
många linjer stör ögonen. Det gäller allt nytt gränssnitt.

**Linjer**

- Delar skiljs åt med luft och yta, inte med linjer: sidopanelen är `@panel` mot innehållets
  `@paper`, verktygsraden likaså. Inga linjer under verktygsrader, mellan rader i
  listor och inställningar, runt sidopanelen, runt kort eller runt bilder.
- Knappar och fält har ingen ram. En knapp är en svag ton (`alpha(@ink, 0.06)`), ett fält en ännu
  svagare. Fältet som används får en linje under sig i accentfärgen.
- Tangentbordets plats visas med en kontur som GTK bara ritar när tangentbordet används.
- Det valda (en bild, en flik) är fyllt med `@sel`, utan ram. Den aktiva raden i en sidopanel och
  det valda temat har dessutom en tunn accentlinje (KLART LUFT 2.0).
- Program har en hårlinje framför varje namn (se Program nedan). Det är det enda undantaget i en lista.
- Kvar får bara linjer som bär något: fönstrets kant mot skrivbordet (mjuk, `daylight.labwc_theme`),
  menyer och popup-fönster som ligger över annat, och indragslinjer i kod.

**Takt**

- Alla rader i Inställningar är lika höga (40 px), vad de än har till höger, och börjar i samma kant.
  En förklaring står nära sin rad och längre från nästa. Före ett nytt avsnitt är luften alltid densamma.
- En sida har ett enda rutnät. Systemmappar och Mappar på Hem står i samma kolumner, från rubrikens kant.
- Ett namn står en gång. Flikarna står i rubrikraden, aldrig på en egen rad: den främsta är platsen själv,
  mappens sökväg eller sidans namn, och de andra bara namn.
- I ett sidofält är Hem den enda raden med symbol: vägen hem hittas utan att läsa. Alla andra rader är ord,
  från samma kant som symbolen, utan tom kolumn. Symboler finns i övrigt bara där de gör något: Bakåt, Framåt,
  Sök, Ny flik, Mer, stäng och fönstrets knappar, alla med namn för skärmläsare och pekare.
- Tangenter står i en egen kolumn, en aning starkare än texten, utan låda runt var och en.
- Program nämns med namnet folk känner, aldrig med sitt interna namn, och bara om de finns på datorn.
- `tests/rhythm_probe.py` mäter det på riktiga fönster.

**Knappar**

- En rad som öppnar något är själv knappen, med ett stilla › i slutet (`Settings.link_row`), inte
  en rad med en Öppna-knapp.
- Det som kan läsas direkt visas direkt (Skrivbordets minne), och det som sköter sig självt får
  ingen knapp (filindexet).
- En knapp som inte kan användas just nu visas inte (`.bar button:disabled`): Bakåt på första
  mappen, Återställ i papperskorgen utan markering. Den behåller sin plats så att inget flyttar sig.
- Det som bara behövs ibland syns först under pekaren eller tangentbordet: Återställ
  bredvid en ändrad inställning, stjärna och spela i spelbiblioteket.
- Hellre ett ord i accentfärgen än en låda (Installera, Bifoga, svarets åtgärder, hälsans förslag).
- Fönstermenyn (högerklick på namnlisten) är Labwcs, och under Wayfire KLART:s egen, utan Alltid överst. Den har Minimera, Fyll skärmen, Helskärm och Alltid överst på
  svenska, med tangenterna.

## KLART LUFT 2.0

Eddies specifikation från december 2026. Den bygger vidare på KLART LUFT och KLART LUGNT; där de
skiljer sig gäller 2.0.

**Gemensamma mått** (`desktop/design.py`, logiska pixlar vid 100 %): fönsterhörn 5, fönsterram 1,
samlad rubrik 44, sidopanel 184, sidopanelens rad 36, innehållets marginal 28, avstånd 16 och 12,
större avsnitt 28, små symboler 16, mappar 40 och minsta klickyta 32. `klart.css` skriver dem som
`$radius`, `$row` och så vidare, och koden hämtar dem från `design`. Inget värde upprepas på egen hand.

**Fönster**: tunn ram, svag skugga, 5 px hörn och monokroma knappar till höger: Minimera, Maximera
och Stäng (Labwc `:iconify,max,close`, GTK `:minimize,maximize,close`, Wayfire `minimize maximize
close`). Bara fönster är rundade; knappar, fält och menyer är raka.

**Maximerat på en stor skärm** (minst 1800 logiska pixlar bred, `design.BIG`) sträcks inte ett fönster ut
med ett tomt mitten. Innehållet blir ett ark mitt på skärmen, nästan så högt som den, och resten av
skärmen täcks av ett dis i temats färg som döljer det bakom (`widgets.Sheet`). Bredden följer innehållet:
1440 för Utforskaren och Terminal, 1080 för text i Anteckningar, AI och Flow. Texten, sidopanelen och
filernas rutor blir 15 % större, eftersom en stor skärm står längre bort. Rader med namn till vänster och
reglage till höger är aldrig bredare än 880 (`widgets.Column`), oavsett hur brett fönstret är.
Maximera en gång till fyller hela skärmen med vanlig text, för det som har nytta av bredden, och en
tredje gång går tillbaka. Symbolen visar vad knappen gör härnäst: den stora rutan så länge det finns mer
att fylla, den lilla när nästa steg är tillbaka. Super + F fyller varje pixel direkt, så det behövs ingen
inställning. På en laptop fyller ett maximerat fönster skärmen som förut. Program som inte är KLART:s
egna bestämmer själva över sin yta och fyller skärmen på en gång.

**Utforskaren** har en samlad rubrik i stället för namnlist och verktygsrad: Bakåt och Framåt till
vänster (de syns från första steget), platsen och programmets namn i mitten (”Hem · Utforskaren”,
brödsmulorna är klickbara), sök, Mer och fönsterknapparna till höger. Adressfältet visas när platsen
klickas eller med Ctrl + L och försvinner med Esc. Sökfältet ligger bakom sin symbol tills det
behövs: klick, Ctrl + F eller att börja skriva i mappen. En ensam plats står mitt i fönstret med ett tyst +
efter sig, och flikarna syns bara när de är två eller fler. Ingen bokstav kapas utan …: platsen går före, och
+, de andra namnen, programmets namn och sökvägens början ger vika i den ordningen (`desktop/tabstrip.py`).
Sidopanelen har ingen rubrik; den aktiva raden har en svag accentton, en tunn accentlinje och lite
fetare text. Systemmappar och egna mappar ritas med samma tunna, monokroma mapp, 40 px, med namnet
centrerat under. Inga färgade kort.

**Program** visar alla program på datorn på en gång, i ett nytt fönster utan att rulla: namnet och ett
eller två ord om vad det är, i raka kolumner, med kategorin i accentfärgen till vänster. Inget behöver
klickas fram, och det som kan installeras står inte emellan utan under Hämta fler. Varje program har en egen
hårlinje framför namnet, i temats linjefärg och så hög som orden, så att ett program skiljs från nästa (Eddies
önskan, januari 2027: utan den flöt raderna ihop). Där pekaren eller tangentbordet är blir hårlinjen och namnet
accentfärgade. Ingen fylld yta bakom: den blev lika bred som kolumnen eller hela raden och syntes mer än orden
(Eddies önskan, januari 2027). Inga linjer emellan på tvären och inga rutor. En kategori eller en
sökning är en lista där varje program har en mening. `tests/program_probe.py` mäter att allt ryms och att
ytan runt orden är densamma under pekaren.

**Sök** (`desktop/searchwindow.py`) är ett fält och svaret under det, 640 brett och mitt på skärmen. Ingen
rubrik, inga symboler, inga tips. Namnet står till vänster och vad det är, eller var det ligger, tystare till
höger, så att ögat läser en kolumn i taget. Högst åtta rader; pilarna når resten. Panelen är så hög som sitt
svar, och fältet står alltid stilla. Den markerade raden ser ut som den aktiva raden i en sidopanel. Kanten
finns eftersom panelen ligger över andra fönster, även vita, precis som en meny. Namnen är 15 px, ett steg
större än i en lista, och på en stor skärm tar texten och bredden samma steg som ett ark (`design.ROOMY`).

**Skärmklipp** (`desktop/clipper.py`): skärmen står still under en slöja och det valda är klart. Inga verktyg och
inga frågor: klippet är kopierat och sparat när knappen släpps. Kanten runt rutan är en linje som bär något,
den syns även på en mörk skärm.

**Ingen klocka.** KLART visar inte tid, datum, batteri eller nät av sig självt, inte heller i Sök. En klocka
tar fokus från arbetet. Eddies beslut i december 2026; föreslå det inte igen.

**Lösenordsfönstret** (`desktop/authwindow.py`) är KLART:s eget, så att det som skyddar datorn ser ut
som resten av den. Rubriken säger vad som kommer att hända (”Installera GIMP”), inte att en
autentisering krävs. Ett fält, Avbryt till vänster och Fortsätt till höger. Ett fel lösenord sägs på
en rad som redan har sin plats, så att inget flyttar sig.

**Namnet** är KLART OS överallt där datorn säger vad den kör: startmenyn, inloggningen, Inställningar
och andra programs rapporter (`packaging/namn`, `scripts/boot-menu`). Gränssnittet nämner aldrig
systemet under; dokumentationen säger öppet att KLART OS bygger på Debian.

**Skrivbord** i Inställningar håller isär tre val: **Utseende** (ljust, mörkt eller efter klockan)
först, sedan **Färgtema** och sist **Bakgrund**. Det som hör till fönstren ligger i **Fönster**:
**Alt + Tab** och **Fönstrens yta** (färgning, frostat glas, genomskinlig terminal), där en tyst rad
under varje val säger vad det gör och när det gäller.

**Färgtema** är en enda lista med varje palett en gång till vänster, och paletten i ljust och mörkt
under varandra till höger, så att bilderna syns bredvid den långa listan i ett fönster som är 900 brett. Bilderna följer raden under pekaren eller tangentbordet; ett klick väljer.
En palett som alltid är mörk säger det på raden, under bilden och vid Ljust och mörkt, så att inget val
skrivs över i det tysta. Ett tema som är gjort för en känsla har den bredvid namnet, och Sök hittar
listan på den. I ett smalt fönster hamnar bilderna under listan.

**Bakgrund** visar paketen som följer dygnet först, sedan bilderna som är likadana hela dygnet. Kortet
är valet: ett klick byter bilden och bockar för kortet, och sidan ligger kvar där den är. Kortets bild är
platsen i dygnets fyra ljus, från vänster till höger, så att inget behöver förklaras.

**Bakgrundspaketen** (`scripts/make-wallpaper-packs`) följer samma idé som gränssnittet:

- En plats per färgtema, i samma ordning som temana, och aldrig ett paket utan ett tema.
- Landskapet är detsamma dygnet runt; bara ljuset ändras. Bytet sker direkt, utan animation.
- Mycket tom himmel, det mörka och detaljerade längst ned och i kanterna, där fönster sällan ligger.
- Platta ytor, dis mellan lagren och ett svagt papperskorn, som i Gryning. Ton mot ton i stället för
  linjer. Inga människor, ingen text, inga märken.
- Det temat lovar gäller bilden också: Glöd är nästan utan blått och mörk även på dagen, Vass och
  Horisont är nästan utan färg. `tests/test_wallpapers.py` kontrollerar det.

## Mörkt läge

Eddies val i januari 2027: vasst, rent och vänligt mot ögonen. Det gäller KLART:s eget mörka läge
(`palette.DARK`). De andra färgtemana har sina egna färger och regler.

- **Text utan sken.** Ett varmt ljusgrått i stället för nästan vitt: 11,8:1 mot sidan, mot 14,0 förut.
  Aldrig under 10, så att texten är skarp.
- **Två ytor.** Rubrikraden och sidopanelen ser ut som en enda mörk yta, och sidan ligger ett steg
  ljusare. Alla ytor är samma blågrå i olika ljushet, så att de skiljs åt utan linjer.
- **Accenten visar var du är** och vad som går att göra, aldrig en rubrik. Rubriker är tystare ord i
  `@muted`, medelfeta (`palette.EVENING_CSS`).
- **Raden du står på** har en svag ton och accentlinjen. Det som är markerat bland annat, filer och
  text, har ingen linje och därför en tydligare ton (`palette.picked`).
- **Fönstrets kant** är en svag ljus linje, eftersom en skugga inte syns mot en mörk bild.
- **Sjön på natten** är dämpad och har lite blått, och månen bländar inte.

`tests/test_palette.py` (Evening) och `tests/test_wallpapers.py` håller fast det.

## Läsbart i alla teman

Varje färgtema ska gå att läsa överallt, inte bara på fönstrets yta. Det mäts på riktiga fönster av
`tests/readable_probe.py`: varje ord i vila, under pekaren och på en vald rad, i alla teman, ljust och
mörkt. Kravet är WCAG AA: 4,5:1 för text och 3:1 för symboler, prickar och reglage.

- Raden du står på har en enda färg, `@sel`, och både `@muted` och `@accent` ska gå att läsa på den.
- Under pekaren blir en ifylld knapp tydligare, aldrig svagare: ett steg mot textens färg.
- Tystare text är tystare genom sin färg (`@muted`), aldrig genom att tonas bort.
- Andra program får färgerna till sina knappar, fält och listor i `applications/chrome.css` (GTK 3) och
  `palette.gtk4_plain` (GTK 4). Namnen på färgerna räcker inte: Adwaita har sina egna inskrivna.
