# Flutter och Dart i KLART

Med Flutter bygger du appar i Dart för Android, iPhone, Linux och webben. I KLART kan du utveckla
och släppa Android-appar direkt. iOS-appar kan bara byggas på en Mac, och KLART kan skicka bygget
dit åt dig.

## Installera

1. Öppna **Utforskaren → Program → Programmera → Flutter** och välj **Installera**. Det hämtar
   systemets del från Debian: Java, Git, byggverktygen för Linux-appar och reglerna som låter
   datorn se en Android-telefon via USB.
2. Starta **Flutter** från Program eller sökningen. Första gången öppnas KLART Terminal och kör
   `klart-flutter installera`:
   - Flutter (stabil version) hämtas till `~/.local/share/klart/flutter`.
   - Androids kommandoradsverktyg hämtas till `~/Android/Sdk`, där Flutter och Android Studio
     letar själva.
   - Båda kontrolleras mot Googles publicerade kontrollsummor innan något packas upp.
   - Androids licensvillkor visas i terminalen. Du läser dem och svarar själv.
   - Analys och telemetri stängs av för både Flutter och Dart.
   - Finns VSCodium installeras tillägget Dart-Code.flutter, och VSCodium får veta var Flutter
     ligger.

Allt ligger i din hemmapp, så Flutter kan uppdatera sig själv med `klart-flutter uppdatera`.

## Utveckla

```
klart-flutter ny min_app     # en ny app i ~/Projekt/min_app, öppnas i VSCodium
cd ~/Projekt/min_app
flutter run                  # på telefonen (USB) eller på datorn (-d linux)
```

Första gången frågar `klart-flutter ny` efter ditt omvända domännamn, till exempel `se.edtau`. Det
blir appens id i Google Play (`se.edtau.min_app`) och går inte att byta efter första släppet.

**Telefon via USB:** slå på *Utvecklaralternativ* och *USB-felsökning* på telefonen, anslut den och
godkänn datorn på telefonen. Kontrollera med `flutter devices`.

## Släppa för Android (Google Play)

```
klart-flutter nyckel         # en gång: din uppladdningsnyckel (keytool frågar efter lösenord)
klart-flutter släpp --höj    # i appens mapp: nytt byggnummer, signerad .aab och .apk
```

- **Nyckeln** ligger i `~/.config/klart/flutter/upload-keystore.jks`, bara läsbar för dig.
  Säkerhetskopiera den och lösenordet utanför datorn.
- **Lösenordet** frågas efter vid varje släpp och lämnas till Gradle i miljön. Det skrivs aldrig
  till någon fil.
- **.aab-filen** (`build/app/outputs/bundle/release/app-release.aab`) laddar du upp i
  [Play Console](https://play.google.com/console) under Testning eller Produktion. Använd
  *Play App Signing*: då signerar Google den slutliga appen, och en förlorad uppladdningsnyckel
  kan bytas.
- **.apk-filen** (`build/app/outputs/flutter-apk/app-release.apk`) kan du dela direkt.
- **Byggnumret:** Google Play kräver ett högre nummer för varje uppladdning. `--höj` ändrar
  `version: 1.0.0+4` till `1.0.0+5` i `pubspec.yaml`.

### En app som inte gjordes med klart-flutter ny

`klart-flutter släpp` lägger själv till signeringen i `android/app/build.gradle.kts` om filen ser
ut som Flutters egen mall. Känner KLART inte igen filen ändras inget, och du lägger till detta före
`buildTypes {`:

```kotlin
signingConfigs {
    create("release") {
        val store = System.getenv("KLART_UPLOAD_KEYSTORE")
        if (store != null) {
            storeFile = file(store)
            storePassword = System.getenv("KLART_UPLOAD_PASSWORD")
            keyAlias = "upload"
            keyPassword = System.getenv("KLART_UPLOAD_PASSWORD")
        }
    }
}
```

Sätt sedan `signingConfig = signingConfigs.getByName("release")` under `release`.

## Släppa för iOS (App Store)

Apple tillåter bara att iOS-appar byggs och signeras på en Mac.

```
klart-flutter ios            # i appens mapp: .github/workflows/ios.yml
```

Lägg appen på GitHub. Arbetsflödet bygger då iOS-appen på en Mac hos GitHub, osignerad, varje gång
du skapar en tagg `v…` eller startar det själv. För att lägga appen på en iPhone eller i App Store
behövs ett betalt Apple Developer-konto och signering på en Mac. Det kan vara en Mac i molnet, till
exempel Codemagic eller GitHub Actions med fastlane.

## Ta bort

Ta bort Flutter i Program. Det tar bort systemets del, men aldrig Git, unzip eller zip om ett annat
program behöver dem. Flutter, Android-verktygen, dina appar och din nyckel i hemmappen ligger kvar.
De tar du bort själv när du vill:

```
rm -r ~/.local/share/klart/flutter ~/Android/Sdk
```
