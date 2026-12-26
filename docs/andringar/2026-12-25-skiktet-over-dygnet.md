## 2026-12-25 – Språngskiktet går upp och ned över dygnet

- **I spel:** i världens hav stiger språngskiktet på eftermiddagen och sjunker på natten, långsamt och olika i varje hav: tio meter åt vardera hållet i
  Karibien, fyra i Clyde, inget under packisen. Den som ligger på 60 meter är gömd på dagen men inte på natten. Scenarierna är som förut.
- **Sonar vet bara det han mätt:** djupet i profilen och svaret på `under skiktet` är från när båten senast var i skiktet. Går det förbi oss medan
  vi ligger på samma djup säger han det och föreslår ett nytt: under det igen, eller strax över det när inget hot är i plottet. Med ett hot i
  plottet är vi gömda där vi ligger, och då är han tyst. Har vi inte varit i skiktet säger han bara att det ligger grundare eller djupare än ett visst
  djup, och föreslår ett djup med marginal. Han ger ett råd om skiktet i taget, och den som ligger kvar får det inte varje halvtimme. Ingen ny order, och samma i telefonen.
- **Mätt** (`kalibrering/README.md`, Språngskiktet över dygnet): ingen stor skillnad för ja-boten i förluster och tid som jagad
  (Norska havet, 28 dygn: 4 förlorade före, 1 efter; jagad 28 mot 30 procent). Rådet om det flyttade skiktet kommer två gånger om dygnet för den
  som ligger på 60 meter och nästan aldrig annars. Den som håller 60 meter: mätt 2026-12-26 (Råden och skiktet). Osäkert: den som sänder ofta i Norska havet var jagad något mer, på bara åtta frön.
- **Var:** `sim/skiktet.py` (sanningen), `sim/stations/layer.py` (mätningen och rådet), stegen i `campaign.py` och `passteatern.py`. En sparfil från före
  ändringen läses som förut, och havet i den får sitt dygn. Tester: `test_skiktet.py`.
