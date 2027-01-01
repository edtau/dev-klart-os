# Visionen, version 1 till 10

Visionen säger vart KLART är på väg: varje version tar bort något som står mellan dig och arbetet. Version 1 är skrivbordet som det var. Här står vad som nu finns av de andra, hur det används och vad som fattas.

Allt är gjort av samma delar som fanns: Sök, Anteckningar, Inställningar och den lokala AI:n. Inget nytt program har kommit till.

| Version | Borta | Så används det |
|---|---|---|
| 2 Tråden | Att leta upp allt igen | Skriv `fortsätt` i Sök. |
| 3 Undan | Att ordna fönster | Slå på **Inställningar → Fönster → Låt fönstren kliva åt sidan**. |
| 4 Klarspråk | Inställningarna | **Super + I**. Gå till ett ord och skriv ett annat. |
| 5 Be | Menyerna | Skriv i Sök: `gör en bok av kapitel 1 till 3, med kartan först`. |
| 6 Arket | Programmen | Skriv siffror under varandra och `Tillsammans =`. **Ctrl + D** ritar. |
| 7 Årsringar | Att spara | **Alt + ↑** i Anteckningar. |
| 8 Samma bord | Att flytta filer | **Inställningar → Nätverk → Samma bord**. |
| 9 Stilla | Fönstret | **F11** i Anteckningar. |
| 10 Klart | Det som var kvar | Börja skriva på det tomma skrivbordet. |

## Sju regler som alltid gäller

1. Inget ropar på dig.
2. Allt går att göra med tangentbordet.
3. Det fungerar utan nät och utan konto. Samma bord använder bara nätet hemma.
4. Under allt ligger vanliga filer.
5. Det som görs går att ta tillbaka.
6. Det känns lätt på en gammal dator.
7. Texten har minst 4,5 : 1 i kontrast, i varje tema, ljust som mörkt.

## 2 Tråden

![Sök visar ett arbete att fortsätta med](bilder/vision-traden.jpg)

Det som är framme samtidigt hör ihop. `fortsätt` öppnar det du höll på med: samma filer i samma program, på samma platser på skärmen, och i Anteckningar på samma rad. Det gäller Wayfire. I Labwc öppnas filerna, men fönstren lägger sig där de vill.

KLART minns bara vilka filer som var framme, i `~/.local/state/klart/arbeten.json`. **Minns vad du öppnar** under Inställningar → Filer stänger av det och tar bort filen.

## 3 Undan

![Kapitlet i mitten, grannarna bakom glas i kanterna](bilder/vision-undan.jpg)

Fönstret du arbetar i ligger i mitten. De andra står kvar i kanterna, bakom glas, med sina namn. **Super + ←** och **→** går till grannen, och med **Shift** ligger två bredvid varandra. Det ändrar hur man arbetar, så du slår på det själv. Av igen, så ligger fönstren där de låg. Bara i Wayfire.

## 4 Klarspråk

![Datorn i hela meningar](bilder/vision-klarsprak.jpg)

Inställningar börjar med datorn i hela meningar: *Ljudet kommer ur högtalarna, ganska lågt.* **Tab** går till nästa ord. Skriv ett annat, så ändras det. **Ctrl + Z** tar tillbaka. Alla inställningar finns också kvar där de var.

## 5 Be

![En begäran och vad den kommer att ge](bilder/vision-be.jpg)

Skriv i Sök vad du vill ha gjort. Du ser vad som kommer att hända, i ord och som bild, innan något har hänt. **Enter** gör det. **Esc** låter bli. `ångra` i Sök tar tillbaka det, eller Ctrl + Z i Utforskaren.

| Be om | Till exempel |
|---|---|
| En bok i PDF av texter och bilder | `gör en bok av kapitel 1 till 3, med kartan först` |
| Packa och packa upp | `packa kapitel 1-3`, `packa upp spel.zip` |
| Flytta och kopiera | `flytta alla bilder i Hämtat till Bilder` |
| Nya namn | `byt namn på bilderna i Sommaren till Båten` |
| Mindre bilder | `gör bilderna i Sommaren mindre` |
| Kasta | `släng spel.zip` |

Filer du har markerat i Utforskaren heter `de här`. Det går också på engelska.

Meningen tolkas av enkla regler på datorn. Förstår de inte, och Ollama finns, kan AI:n på datorn läsa den i stället. Den svarar bara med vad som ska göras och vilka ord du skrev. Den får inga sökvägar, kan inte lägga till ord och gör inget själv: svaret visas som allt annat, och du trycker Enter.

Så bra förstår modellerna tretton meningar som reglerna inte kan (`tests/ask_trial.py`, på en molndators processor):

| Modell | Rätt | Förstods inte | Fel | Tid |
|---|---|---|---|---|
| qwen3.5:0.8b | 7 | 3 | 3 | 4 s |
| qwen3.5:2b | 11 | 1 | 1 | 7 s |
| qwen3.5:4b | 11 | 1 | 1 | 13 s |

Den minsta används därför inte till det här. Felet de två andra gör är att läsa *kopiera* som *flytta*, och det syns innan du trycker Enter.

Inget skrivs över och inget raderas. Det som kastas ligger i Papperskorgen.

## 6 Arket

![Text, siffror och en ritad karta på samma sida](bilder/vision-arket.jpg)

Skriv siffror under varandra i Anteckningar och avsluta med `Tillsammans =`. Ändra en siffra, så följer summan med. En uträkning går också mitt i en mening: `Tillsammans / 4 =`. **Ctrl + D** ritar för hand. Sidan är fortfarande en vanlig textfil, och strecken en SVG-fil bredvid.

## 7 Årsringar

![Lager under sidan, ett struket stycke är upplyst](bilder/vision-arsringar.jpg)

Det du har strukit ligger kvar under sidan. **Alt + ↑** visar lagren, med namn efter vad som hände: *innan du strök slutet*. Det strukna är upplyst. **Enter** tar tillbaka stycket, **F2** ger lagret ett eget namn och **Delete** glömmer det för alltid. Lagren ligger i `.arsringar` bredvid sidan, högst 60 per sida.

## 8 Samma bord

![Kapitlet på skrivbordet, mitt i meningen från den andra datorn](bilder/vision-bord.jpg)

Två datorer med KLART i samma hem delar Anteckningar direkt med varandra. Visa en kod på den ena och skriv den på den andra, en gång. Sedan finns det du skriver på båda inom ett par sekunder, och markören står där du slutade.

**Har båda ändrat** medan de var ifrån varandra möts ändringarna, mening för mening. Har de ändrat samma ord i samma mening gäller det som skrevs sist. Det andra ligger som ett lager under sidan på båda datorerna, *det laptopen skrev*.

**Telefonen** visar sidan du har öppen. Slå på **Visa på telefonen** och rikta kameran mot rutan. Den kan bara läsa.

Så är det skyddat:

- Inget är öppet mot nätet förrän två datorer känner varandra, eller medan en kod visas.
- Koden ger en egen nyckel för just de två datorerna. Allt mellan dem går krypterat med TLS 1.3 och den nyckeln. Utan den kommer ingen in, och ingen kan låtsas vara den andra datorn.
- Bara adresser i hemmets eget nät får svar. Inget konto, ingen server, inget utanför.
- En annan dator når bara sidor och bilder i Anteckningar.
- Telefonen är undantaget: **dit går texten okrypterad** i ditt eget nät, bakom en hemlig adress som är ny varje gång. Använd den inte på ett nät du delar med andra.

## 9 Stilla

![Text rakt på landskapet, bara sista meningen är tydlig](bilder/vision-stilla.jpg)

**F11** i Anteckningar lägger sidan rakt på landskapet. Bara meningen du skriver är tydlig. När du slutar skriva för att läsa blir allt lika tydligt igen. Bilden beslöjas precis så mycket som texten behöver, räknat på just den bilden. **Esc** går tillbaka.

## 10 Klart

![Ett brev som började på det tomma skrivbordet](bilder/vision-klart.jpg)

Inget fönster är öppet. Börja skriva. `Kära Anna,` blir ett brev, rader med streck en lista, siffror en uträkning och allt annat en sida. Den får namn efter vad som står i den och ligger i Anteckningar. **Esc** när du är klar. Stängs av under Inställningar → Skrivbord.

## Vad som inte är gjort

- Inget av det här är provat på en riktig dator än. Det är provat i Wayfire och Labwc utan skärm, varje gång koden ändras ([arbetsflödet](../.github/workflows/vision.yml)).
- Samma bord är provat med två datorer i samma maskin, inte mellan två riktiga datorer på ett trådlöst nät, och inte med en riktig telefon.
- Be kan åtta saker. Allt annat får du göra som förut.
- Fler luckor står i [begränsningarna](BEGRANSNINGAR.md).
