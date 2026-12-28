# Lokal AI i KLART OS

KLART OS har lokal AI för att skriva, programmera och fråga om bilder. Allt körs på datorn med [Ollama](https://ollama.com). Frågor, svar och bilder lämnar aldrig datorn. Internet behövs bara när du hämtar en modell.

## Kom igång

1. Tryck **Super + A** eller sök efter **AI** med Super + Mellanslag.
2. Välj **Skriva**, **Kod**, **Bild** eller **Datorn** (Ctrl + 1, 2, 3, 4).
3. Första gången visas vilken modell som behövs och hur stor den är. Klicka **Hämta**.
4. Skriv en fråga och tryck Enter. Skift + Enter ger ny rad, Esc stoppar svaret och Ctrl + N börjar om.

I **Bild** bifogar du en bild med knappen, med Ctrl + O, genom att dra in den eller genom att klistra in en skärmbild med Ctrl + V. Modellen beskriver bilden, läser av text och svarar på frågor om den.

I **Datorn** svarar KLART-hjälpen på frågor om KLART och Debian 13. Den läser KLART:s dokumentation och vad datorn har just nu (version, paketkällor, tjänster som misslyckats), men kör aldrig något själv. Direkt under frågan, innan modellen har börjat svara, visar KLART de rader ur dokumentationen som frågan gäller, ordagrant. Rätt kommando syns alltså på en sekund, även när modellen tar en minut på en äldre processor eller svarar fel. Samma sak i en terminal: `klart fråga hur uppdaterar jag?`. `klart fråga --prov` ställer tio provfrågor och räknar rätt svar.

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
klart-ai hamta                        # hämta modellen för att skriva och bilder
klart-ai hf "svenska"                 # fler modeller från Hugging Face som ryms
```

## Fler modeller från Hugging Face (förberett)

`klart-ai hf ORD` söker bland GGUF-modeller på Hugging Face, läser filstorlekarna och väljer den bästa kvantiseringen (helst Q4_K_M) som ryms i halva arbetsminnet. Svaret är ett namn som `hf.co/ägare/modell:Q4_K_M`, som går att hämta med `ollama pull` och välja i inställningarna. Sökningen skickar bara sökorden. Den kommer in i inställningarna i ett senare steg.

## Tekniskt

- Paketet `klart-ollama` är Ollamas officiella utgåva (versionen står i `packaging/OLLAMA`), kontrollerad mot utgåvans SHA256-lista. CUDA-, ROCm- och MLX-biblioteken är borttagna. Det gör paketet 23 MB i stället för 1,4 GB.
- Ollama lyssnar bara på 127.0.0.1:11434. Den startas som användartjänst (`systemctl --user start ollama`) när AI-fönstret öppnas och släpper modellen ur minnet efter fem minuter utan frågor.
- Modellerna sparas i `~/.ollama/models`. I livesystemet hamnar de i arbetsminnet och försvinner vid omstart.
- Att skapa bilder kräver i Ollama ett NVIDIA-kort med minst 12 GB och CUDA. Det ingår inte i KLART än.
