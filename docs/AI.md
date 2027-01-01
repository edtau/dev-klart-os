# Lokal AI i KLART OS

KLART OS har lokal AI för att skriva, programmera, fråga om bilder och göra egna bilder och egen musik. Allt körs på datorn, det som skrivs med [Ollama](https://ollama.com). Frågor, svar och bilder lämnar aldrig datorn. Internet behövs bara när du hämtar en modell.

## Kom igång

1. Tryck **Super + A** eller sök efter **AI** med Super + Mellanslag.
2. Välj **Skriva**, **Kod**, **Bild**, **Datorn**, **Samtal** eller **Musik** (Ctrl + 1 till 6).
3. Första gången visas vilken modell som behövs och hur stor den är. Klicka **Hämta**.
4. Skriv en fråga och tryck Enter. Skift + Enter ger ny rad, Esc stoppar svaret och Ctrl + N börjar om.

I **Bild** beskriver du en bild så görs den på datorn (se [Bilder och musik](#bilder-och-musik)). Vill du i stället fråga om en bild du har, bifogar du den med knappen, med Ctrl + O, genom att dra in den eller genom att klistra in en skärmbild med Ctrl + V. Modellen beskriver bilden, läser av text och svarar på frågor om den.

I **Datorn** svarar KLART-hjälpen på frågor om KLART och Debian 13. Den läser KLART:s dokumentation och vad datorn har just nu (version, paketkällor, tjänster som misslyckats), men kör aldrig något själv. Direkt under frågan, innan modellen har börjat svara, visar KLART de rader ur dokumentationen som frågan gäller, ordagrant. Rätt kommando syns alltså på en sekund, även när modellen tar en minut på en äldre processor eller svarar fel. Samma sak i en terminal: `klart fråga hur uppdaterar jag?`. `klart fråga --prov` ställer tio provfrågor och räknar rätt svar.

I **Samtal** resonerar AI med dig: den säger vad den håller med om och vad den tvivlar på, ger skäl och ställer högst en fråga tillbaka.

## Bilder och musik

**Bild** gör en bild av det du beskriver, och **Musik** gör musik. Första gången hämtas det som behövs: FLUX.2 klein för bilder (5,2 GB) och ACE-Step för musik (3,3 GB), var och en med en egen motor. Ollama behövs inte för dem.

- **Tiden sägs innan du börjar.** Första gången är den en gissning från processorn, sedan vad din dator faktiskt har behövt. På fyra trådar i en server utan grafikkort tog en bild 7 minuter och 30 sekunder musik 2 minuter. En nyare laptop med åtta kärnor bör klara en bild på några minuter. Ett grafikkort med Vulkan används av sig självt, om det inte är avstängt under Inställningar → AI.
- **Bilden syns medan den görs**, suddig först. Esc stoppar, och dina ord står kvar i fältet. Stäng gärna fönstret: bilden görs klart och KLART säger till. Allt annat på datorn går före.
- **Formen säger du sist, efter ett komma**: `en katt, liggande`, `stående` eller `stor`. För musik säger du längden: `45 sekunder`, `2 minuter`, högst fyra.
- **Sång**: skriv beskrivningen, en tom rad och sedan texten.
- **Engelska ger bäst bilder.** Finns modellen för Skriva på datorn översätter den din svenska beskrivning först, och under bilden står hur den tolkades.
- Allt sparas i **Gjort med AI** i Bilder eller Musik, med namn efter det du bad om. Filerna säger att de är gjorda med AI, men inte vad du skrev eller vems dator det var. Tystnaden efter sista tonen klipps bort.
- Bilder görs bara av ord, aldrig av ett foto någon har tagit.

På en långsam dator görs bilden i två steg i stället för fyra. Det halverar tiden och ger något mindre detaljer.

### Låtar som MIDI, och trummor till en egen låt

Under **Musik** kan du få noter i stället för ljud. Välj **Som MIDI** bredvid fältet, eller skriv det: `glad poplåt om sommaren som midi, 3 minuter`. Inget extra behöver hämtas.

- **En hel låt**: intro, vers, refräng, brygga och slut, med melodi, ackord, matta, bas och trummor på var sitt spår. Det du skriver bestämmer: stil (pop, rock, jazz, visa, vals, Amiga och fler), känsla, tempo (`120 bpm`), tonart (`i A-moll`), längd, instrument (`med gitarr och stråkar`) och vad som ska bort (`utan trummor`).
- **Trummor till din låt**: välj **Bifoga MIDI**, tryck Ctrl + O eller dra in en `.mid`. Skriv hur trummorna ska låta (`jazzigt`, `hårdare`, `lugna`), eller lämna fältet tomt. KLART lyssnar efter takten, basen och var låten är stark och svag. Du får en ny fil med allt som fanns i din, och en med bara trummorna att dra in i ett projekt du redan har öppet. Din egen fil ändras aldrig.
- **Språkmodellen under Skriva tänker ut låten**: stil, tonart, ackord, början på melodin och delarnas ordning. KLART spelar den. Utan en modell väljer KLART själv, och det står i svaret.
- **Spela** låter KLART:s egna enkla instrument spela låten. Det är en skiss av ljudet. De riktiga ljuden väljer du i ett musikprogram.
- **LMMS** finns i Program → Hämta fler. Där syns också **Ändra i LMMS** under låten.
- **FL Studio**: File → Import → MIDI file, eller dra in filen. **GarageBand på Mac**: dra in filen under spåren. **GarageBand på iPhone och iPad**: lägg filen i Filer och öppna den från Loop Browser → Filer. Där blir varje spår ett klaviaturspår, så dra filen med bara trummor till ett trumspår.

Sångtext skrivs inte in i noterna, och en låt som är inspelad fritt, utan metronom, får trummor som kan hamna fel. Det sägs i så fall.

Utan internet: lägg filerna i en mapp och starta med `KLART_SKAPA_HYLLA=/mappen klart-ai hamta rita`. Listan med adresser och kontrollsummor finns i `desktop/create.py`, och en fil med fel kontrollsumma kastas.

## En hel bok

Sök efter **Boken**, eller högerklicka på ett dokument i Utforskaren → AI → **Rätta hela dokumentet**. KLART läser en `.odt` eller `.docx` några stycken i taget och letar stavfel, särskrivningar, upprepade ord och fel i grammatiken. Välj hela boken eller ett kapitel. Tiden står där innan du börjar.

- Arbetet pågår utan fönstret. Stäng det, logga ut eller stäng av datorn: det fortsätter där det var. **Pausa** stannar direkt.
- Förslagen visas ett i taget i din egen mening. **Enter** tar med, **Delete** hoppar över, **Shift + Enter** tar med alla likadana, vänsterpilen går tillbaka. Är stället rätt men inte ordet: **F2** och skriv ditt eget.
- Dokumentet ändras aldrig. Det du säger ja till skrivs i en kopia bredvid, **Boken rättad**. Förslag utan svar blir spårade ändringar, som Writer och Word frågar om.
- Ställer du en fråga till AI:n under tiden väntar den på sin tur. Pausa boken om det är bråttom.
- Du kan skriva vidare i boken under tiden. Bara det som är nytt läses, och förslag i stycken du har ändrat tas inte med.
- KLART stoppar det som inte ser ut som en rättelse: andra siffror, andra namn, bortplockade eller utbytta ord, och talspråk som *nån*, *dom* och *va*.

Det är en korrekturläsare, inte en redaktör. Mätt på egna kapitel med kända fel, med bara de instruktioner som en AMD FX har (`tests/book_trial.py`, `bokprov.yml`):

| Modell | Hittade fel, svenska | Engelska | Onödiga förslag på 1 270 ord | Ord i timmen |
|---|---|---|---|---|
| Gemma 4 mellan (6,6 GB) | 24 av 32 | 14 av 16 | 2 | 8 500 |
| Gemma 4 liten (4,6 GB) | 13 av 32 | 14 av 16 | 1 | 16 000 |
| Gemma 4 stor (8 GB) | 21 av 32 | 15 av 16 | 2 | 2 700 |

KLART väljer den mellersta med 10 GB minne eller mer. Den stora är tre gånger långsammare och inte bättre på svenska. Qwen 3.5 hittade färre fel och Ministral 3 ändrade sådant som var rätt.

## Flera modeller: AI-modeller

**AI-modeller** är en butik för modeller. Sök efter `modeller`, klicka på modellens namn uppe till höger i AI-fönstret (**Ctrl + M**) och välj **Fler modeller …**, eller gå via **Inställningar → AI**.

- Hämta så många du vill, även flera samtidigt. De ligger kvar tills du tar bort dem.
- Listan visar först det som finns på datorn, sedan det som ryms i minnet med KLART:s eget val överst, och sist det som kräver mer minne.
- Till vänster väljer du vad modellen ska användas till: skriva, samtal, kod, se på bilder, skapa bilder, skapa musik, eller **Utan spärrar**: modeller som är tränade för att inte vägra svara. Kontrollera själv det de säger.
- Skriv ett ord som inte finns i listan och tryck Enter för att söka på Hugging Face. Bara orden skickas. Bara modeller som ryms i datorns minne visas, och KLART har inte provat dem.
- Varje läge i AI-fönstret minns sin egen modell. Skriva styr Datorn och Samtal tills du väljer något annat där.

Listan finns i `desktop/models.py`.

## Vilka modeller KLART väljer

Under **Inställningar → AI** syns vad datorn har och vilka modeller KLART väljer. Valet utgår från arbetsminnet, eftersom Ollama i KLART räknar på processorn. Samma modell används för att skriva och för bilder, så en liten dator hämtar bara två modeller.

| Nivå | Arbetsminne | Skriva och bilder | Kod |
|---|---|---|---|
| Lätt | under 6 GB | qwen3.5:0.8b (1,3 GB) | qwen2.5-coder:0.5b (0,4 GB) |
| Lagom | 6–11 GB | qwen3.5:2b (3,1 GB) | qwen2.5-coder:1.5b (1,0 GB) |
| Stark | 12–23 GB | qwen3.5:4b (4,0 GB) | qwen2.5-coder:3b (1,9 GB) |
| Kraftfull | 24–47 GB | qwen3.5:9b (7,6 GB) | qwen2.5-coder:7b (4,7 GB) |
| Arbetsstation | 48 GB och mer | qwen3.5:9b (7,6 GB) | qwen2.5-coder:14b (9,0 GB) |

En processor utan AVX2 får en nivå lägre, eftersom svaren annars blir för långsamma. Med lite ledigt diskutrymme väljs mindre modeller. Du kan välja en annan modell i inställningarna och ta bort hämtade modeller där.

De minsta modellerna är snabba men gör fel, särskilt på svenska. Använd dem som hjälp, inte som facit.

## Terminalen

`klart-ai` gör samma sak utan fönster:

```sh
klart-ai dator                        # vad datorn har och vilka modeller som väljs
klart-ai fraga "Sammanfatta: ..."     # skriva
klart-ai fraga --kod "..."            # kod
klart-ai fraga --bild bild.png "..."  # fråga om en bild
klart-ai modeller                     # butikens modeller: vad som finns, ryms och kräver mer
klart-ai hamta                        # hämta modellen för att skriva och bilder
klart-ai hamta dolphin3:8b            # hämta en annan modell
klart-ai hamta rita                   # det som gör bilder (eller musik)
klart-ai skapa bild "en röd stuga"    # en bild i Bilder → Gjort med AI
klart-ai skapa musik "lugn gitarr"    # musik i Musik → Gjort med AI
klart-ai skapa midi "glad poplåt"      # en hel låt i noter (.mid)
klart-ai skapa trummor min.mid "jazz"  # trummor till en egen låt
klart-ai bok Roman.odt                # rätta en hel bok, i timmar och av sig själv
klart-ai bok                          # hur långt den har kommit
klart-ai hf "svenska"                 # fler modeller från Hugging Face som ryms
```

## Hugging Face

KLART söker bland GGUF-modeller, läser filstorlekarna och väljer den bästa kvantiseringen (helst Q4_K_M) som ryms i halva arbetsminnet. Namnen ser ut som `hf.co/ägare/modell:Q4_K_M` och hämtas av Ollama.

## Tekniskt

- Paketet `klart-ollama` är Ollamas officiella utgåva (versionen står i `packaging/OLLAMA`), kontrollerad mot utgåvans SHA256-lista. CUDA-, ROCm- och MLX-biblioteken är borttagna. Det gör paketet 23 MB i stället för 1,4 GB.
- Ollama lyssnar bara på 127.0.0.1:11434. Den startas som användartjänst (`systemctl --user start ollama`) när AI-fönstret öppnas och släpper modellen ur minnet efter fem minuter utan frågor.
- Modellerna sparas i `~/.ollama/models`. I livesystemet hamnar de i arbetsminnet och försvinner vid omstart.
