# Unity och Unity Spark i KLART

Båda finns i **Utforskaren → Program → Programmera**, eller sök efter `unity`. Du behöver ett konto hos Unity.

## Unity

**Installera** lägger till Unitys eget arkiv för Debian och hämtar **Unity Hub**, omkring 50 MB. KLART har Unitys
nyckel med sig, så arkivet måste vara signerat av Unity. Från det arkivet får bara Unity Hub installeras, aldrig
något annat. Tar du bort programmet försvinner arkivet också.

Första gången visar Unity Hub sina villkor. Läs dem, logga in med ditt Unity-konto och välj **Install Editor**.
Redigeraren hamnar i `~/Unity/Hub/Editor` och tar omkring 9 GB per version.

Ny version av Unity Hub:

```sh
sudo apt update && sudo apt install --only-upgrade unityhub
```

Spara dina projekt i mappen Projekt. KLART känner igen ett Unity-projekt, så **fortsätt** i Sök öppnar det igen.

**Vad datorn behöver.** Unity stöder Ubuntu, inte Debian, med ett Nvidia-kort med Nvidias egen drivrutin eller ett
AMD-kort. I KLART:s prov på Debian 13 startar Unity Hub, redigeraren 6000.7 går att installera och alla bibliotek den
behöver finns. Redigeraren är inte provad med inloggning och ett riktigt grafikkort. Unity rekommenderar minst 8 GB
minne.

## Unity Spark

Unity Spark körs i webbläsaren: du beskriver ett spel, och en AI bygger det. Det är en stängd beta, så Unity måste ha
bjudit in din e-postadress, och du måste vara minst 18 år.

Spark behöver WebGPU. Firefox på Linux har inte det, och i Chromium är det avstängt för de flesta grafikkort på
Linux. Därför öppnar KLART Spark i ett eget Chromium-fönster där WebGPU är på, med en egen profil. Dina andra
webbsidor påverkas inte, och Spark ser inget av det du har i Firefox. Chromium hämtas från Debian om det saknas.

Säger Spark att grafikkortet inte räcker är det kortet eller drivrutinen som saknar WebGPU. På Linux fungerar det
säkrast med nyare Intel-grafik och med Nvidia med Nvidias egen drivrutin. AMD är på väg.

Din inloggning och dina webbkakor för Spark ligger i `~/.local/share/klart/unity-spark`. Ta bort mappen för att
börja om.
