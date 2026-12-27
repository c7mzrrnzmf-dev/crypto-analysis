# KI-Marktüberwachung

Erstellt: 2026-12-27 07:38 UTC

# KI‑Krypto‑Managementbericht

## 1. Executive Summary  
Der vorliegende Bericht basiert ausschließlich auf den übermittelten Daten. Er liefert eine strukturierte Analyse der aktuellen Markt‑ und Risikosituation, identifiziert die stärksten Momentum‑Coins, bewertet die Risiko‑Rendite‑Rankings, prüft technische Kaufsignale und bewertet die Backtest‑Ergebnisse. Die wichtigsten Erkenntnisse sind:

| Kategorie | Kernergebnis |
|-----------|--------------|
| Momentum | VVVUSD, ALGOUSD, STRKUSD, TRUSTUSD, USELESSUSD zeigen die stärksten 30‑Tage‑Renditen. |
| Risiko‑Rendite | INITUSD hat die höchste Sharpe‑Rate, gefolgt von STRKUSD, VVVUSD, TRUSTUSD. |
| Technische Signale | 6 von 10 Momentum‑Coins (VVVUSD, PEPEUSD, ALGOUSD, STRKUSD, TRUSTUSD, RAYUSD, USELESSUSD) signalisieren Kauf. |
| Backtest | Alle Holding‑Perioden (7, 14, 30 Tage) zeigen negative durchschnittliche Renditen, niedrige Gewinnrate und ein kumuliertes Verlust‑Profil von –100 %. |
| Risiken | Hohe Volatilität, starke Max‑Drawdowns, negative Sharpe‑Raten bei mehreren Coins, fehlende Preis‑Informationen (z. B. PEPEUSD). |

---

## 2. Marktüberblick  
Die Daten umfassen 10 Momentum‑Coins und 10 Risiko‑Rendite‑Coins, wobei einige Symbole (z. B. ZGBPZUSD, AUDUSD, ZEURZUSD) aus dem Forex‑Segment stammen. Die meisten Coins zeigen negative langfristige Renditen (90‑, 180‑, 365‑Tage), während ein kleiner Teil (VVVUSD, INITUSD, STRKUSD, TRUSTUSD) positive kurzfristige Renditen aufweist. Die Volatilität variiert stark, von 0,0567 (ZGBPZUSD) bis 2,8336 (STRKUSD).

---

## 3. Momentum‑Analyse  
### Stärkste Momentum‑Coins (30‑Tage‑Return)  
| Symbol | 30‑Tage‑Return | RSI14 | Technisches Signal |
|--------|----------------|-------|--------------------|
| STRKUSD | 0,9764 | 62,21 | ✔ |
| TRUSTUSD | 0,6589 | 57,48 | ✔ |
| USELESSUSD | 0,7038 | 62,92 | ✔ |
| ALGOUSD | 0,2981 | 54,47 | ✔ |
| VVVUSD | 0,2632 | 66,78 | ✔ |
| PEPEUSD | 0,1086 | 52,49 | ✔ |
| RAYUSD | 0,027 | 56,06 | ✔ |

**Interpretation**  
- STRKUSD, TRUSTUSD und USELESSUSD weisen die höchsten kurzfristigen Renditen auf, jedoch sind ihre Volatilität (2,83; 1,70; 1,65) und Max‑Drawdowns (–0,91; –0,89; –0,93) hoch.  
- VVVUSD und ALGOUSD zeigen moderate Renditen bei vergleichsweise moderater Volatilität (1,21; 1,10).  
- PEPEUSD hat die niedrigste Rendite, aber ein technisches Signal ist vorhanden.

---

## 4. Risiko‑Rendite‑Analyse  
### Sharpe‑ und Sortino‑Raten  
| Symbol | Sharpe | Sortino | Volatilität | Max‑Drawdown |
|--------|--------|---------|-------------|--------------|
| INITUSD | 2,6462 | 4,4614 | 2,3949 | –0,9537 |
| STRKUSD | 1,636 | 4,1298 | 2,8336 | –0,9096 |
| VVVUSD | 0,9907 | 1,6031 | 1,2122 | –0,7203 |
| TRUSTUSD | 1,2418 | 2,5999 | 1,7055 | –0,8921 |
| ALGOUSD | 0,0865 | 0,1452 | 1,0996 | –0,7651 |
| PEPEUSD | –0,0726 | –0,0998 | 0,936 | –0,8360 |

**Interpretation**  
- INITUSD liefert die beste Risiko‑Rendite‑Performance, jedoch mit sehr hoher Volatilität.  
- STRKUSD und TRUSTUSD kombinieren gute Sharpe‑Raten mit hohen Max‑Drawdowns.  
- VVVUSD und ALGOUSD haben positive Sharpe‑Raten, aber die Renditen sind relativ gering.  
- PEPEUSD weist negative Sharpe‑ und Sortino‑Raten auf, was auf ein hohes Risiko bei niedriger Rendite hinweist.

---

## 5. Technische Signale  
Von den 10 Momentum‑Coins signalisieren 7 ein Kauf (VVVUSD, PEPEUSD, ALGOUSD, STRKUSD, TRUSTUSD, RAYUSD, USELESSUSD). Die übrigen 3 (ZGBPZUSD, AUDUSD, ZEURZUSD) zeigen kein Signal.  

**Risiko**  
- Technische Signale allein sind keine Kaufempfehlung.  
- Einige Signale (z. B. PEPEUSD) sind bei sehr niedriger Preis‑Information (close = 0,0) unklar.  

---

## 6. Backtest‑Bewertung  
| Holding‑Days | Trades | Avg. Return | Median Return | Win‑Rate | Best Trade | Worst Trade | Compounded Return |
|--------------|--------|-------------|---------------|----------|------------|-------------|-------------------|
| 7 | 865 | –0,03 % | –2,338 % | 39,77 % | 362