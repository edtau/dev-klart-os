# Språk i KLART

KLART skrivs på svenska. Den svenska texten är nyckeln, och varje annat språk är en fil bredvid
`desktop/lang.py`, med språkets kod som namn: `desktop/en.json` för engelska, `desktop/de.json`
för tyska. Det finns ingen annan lista över språk. Språkvalet i Inställningar → System, orden på välkomstbladet,
installeraren, Labwcs meny, sessionens `LANGUAGE`, `klart-update` och språkprovet hittar filen själva.

## Lägga till ett språk

1. Kopiera `desktop/en.json` till `desktop/<kod>.json`, till exempel `desktop/de.json`. Koden är
   två eller tre små bokstäver.
2. Skriv om de fem raderna överst om språket självt:

   | Nyckel | Vad | Engelska | Exempel, tyska |
   |---|---|---|---|
   | `#namn` | Språkets namn på språket självt, som listan visar det | `English` | `Deutsch` |
   | `#locale` | Den locale installeraren ger systemet | `en_US.UTF-8` | `de_DE.UTF-8` |
   | `#gettext` | `LANGUAGE` för program som KLART startar | `en_GB:en` | `de_DE:de` |
   | `#decimal` | Decimaltecknet | `.` | `,` |
   | `#klocka` | Tecknet mellan timmar och minuter | `:` | `:` |

3. Översätt värdena. Nycklarna är den svenska texten och ändras aldrig. Fält som `{n}` och `{name}`
   ska stå kvar i översättningen, med samma namn. En rad som saknas visas på engelska, och saknas den
   där också visas svenskan, så ingen text blir tom.
4. Prova: `make test` kontrollerar filens huvud och fält (`tests/test_sprak.py`). Språkprovet läser
   varje text i KLARTs fönster på språket och ska ge 0 fel: `tests/lang_probe.py <kod>`. Det körs
   för varje språkfil i `gui.yml`.

## Vad som ännu inte följer ett tredje språk

- Spelbiblioteket (`vendor/emu`) har en egen engelsk ordlista och visar svenska för andra språk än
  engelska. Ändringen görs i `edtau/emu` (`vendor/emu/VENDOR.md`).
- Programmens egna menyposter (`*.desktop`) har bara `Name[en]`. Andra språk visar namnet på svenska
  tills en rad `Name[<kod>]` läggs till.
- Kunskapen för KLART-hjälpen (`docs/kunskap`) är på svenska. På andra språk läggs KLARTs tangenter,
  program och inställningar till på språket (`expert.in_other_words`), och ur resten visas bara kommandon
  och tangenter.
- AI:ns instruktioner är vanliga rader i språkfilen. Saknas de är de på engelska.
