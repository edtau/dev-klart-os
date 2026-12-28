# emu i KLART OS

Låst kopia av [edtau/emu](https://github.com/edtau/emu), eftersom ISO-bygget inte kan läsa det privata förrådet.

- Commit: `2fed8e6cc21191f3dcafe42b1031e633c64a27c6`
- Ändra inte filerna här. Gör ändringen i edtau/emu, kör `pytest` där och kopiera sedan in mapparna `emu/` och `tests/` igen. Uppdatera commiten ovan.
- `tests/test_retro.py` kontrollerar att commiten är angiven och att kopian är fri från `__pycache__`. CI-provet `Retro games` kör emu:s egna tester mot kopian.
