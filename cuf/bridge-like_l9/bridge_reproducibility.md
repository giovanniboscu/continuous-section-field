# Riproducibilità — bridge-like_l9

## 1. Ambiente e collocazione

Usare la versione del repository `giovanniboscu/continuous-section-field` al commit `7e99ab1f66656b0377bb41b67ae673caa3d605d6`, o una versione compatibile. Questo pacchetto aggiunge esempi, non contiene né installa il solver.

Estrarre la cartella `bridge-like_l9` sotto `cuf/` del repository oppure in una cartella a scelta, purché `csf` sia importabile nell'ambiente Python attivo. I riferimenti tra file del pacchetto sono relativi e non richiedono il nome assoluto di una directory.

Le dipendenze sono quelle del progetto di origine. Per i test e gli strumenti qui inclusi sono usati Python, NumPy, PyYAML, SciPy e Matplotlib. Non è stato introdotto un nuovo backend FEM.

## 2. Ispezione della geometria

Dalla radice di `bridge-like_l9`:

```bash
python3 tools/plot_section.py
```

Il disegno generato evidenzia i 14 domini e gli 84 punti globali di interpolazione. Non è la deformata.

Facoltativamente, con il comando CSF installato:

```bash
cd models
csf-actions bridge_geometry_L9_14domains.yaml action.yaml
```

Questo secondo workflow usa gli strumenti di visualizzazione/proprietà di CSF e non è stato eseguito qui. Le proprietà pesate da E non vanno confuse con quelle puramente geometriche. La verifica geometrica precedente ha dato area non pesata **11.456921 m²**, contorno originale conservato, assenza di sovrapposizioni positive e quadrilateri convessi con Jacobiani positivi.

## 3. Test automatici

```bash
bash run_tests.sh
```

Esito ottenuto: **30 test, 0 fallimenti, 0 errori**. Comprendono:

- lettura reale dei due casi, del modello e delle proprietà E/G/nu;
- generazione della L9 con il registro dei plugin reale;
- compatibilità dei percorsi relativi dei componenti composite;
- vettori dei carichi, loro costanza longitudinale e risultanti;
- confronto analitico del carico L9 di bordo e lavoro virtuale quadratico;
- identità della matrice degli incastri con quella dell'adapter originale;
- separazione tra carichi e vincoli, controlli degli input e comportamento dei launcher;
- campionamento degli spostamenti soltanto su punti materiali della sezione.

I test dei soli carichi impiegano anche fixture longitudinali leggere. La loro funzione è isolare la proiezione; non sostituiscono la soluzione strutturale.

## 4. Smoke test end-to-end

```bash
python3 tools/smoke_check.py both
# oppure: ... bending / ... torsion
```

Esegue il runner reale del progetto con:

- 14 domini e 84 funzioni L9, invariati;
- due elementi longitudinali di grado 1;
- quadratura sezionale di ordine 3;
- MITC e verifica d'assemblaggio attivi;
- una sola impostazione di equilibration, pari a 1.

Entrambi hanno completato assemblaggio, soluzione, report e checkpoint. Lo script controlla spostamenti finiti e non banali, segno dello spostamento verticale nel bending, rispetto degli incastri, rilettura del checkpoint e una ricostruzione di tensione interna con C fornita dal modello CSF.

I file temporanei, inclusi i diagnostici relativi prodotti dal solver, sono confinati nella directory temporanea dell'esecuzione e non vengono consegnati come risultati del benchmark.

**Avviso osservato:** il solver ha segnalato una matrice mal condizionata (`rcond ≈ 1.65e−16`) per entrambe le esecuzioni ridotte. Il superamento degli smoke test significa che la catena di implementazione è eseguibile; non implica accuratezza o convergenza delle risposte.

## 5. Esecuzioni baseline

```bash
csf-cuf cases/bending_lagrangeL9_14domains_FEM10.yaml
csf-cuf cases/torsion_lagrangeL9_14domains_FEM10.yaml
# oppure
bash run_both.sh
```

Le configurazioni baseline mantengono il riferimento originale: 10 elementi longitudinali, grado 6, Gauss sezionale 8, MITC, eq1–eq5. Con 84 funzioni trasversali e 61 nodi longitudinali risultano **15372 gradi di libertà prima dei vincoli**, più 504 equazioni di incastro nel sistema KKT. Valutare memoria e tempi prima del lancio. Il numero di elementi longitudinali non è il numero di patch L9.

I casi non contengono `problem.adapter`, `problem.load_adapter` o `problem.constraint_adapter`: con `problem.type: composite` la selezione dei componenti risiede esclusivamente nei due YAML in `problems/`.

Le esecuzioni baseline NON sono state effettuate in questa consegna. Di conseguenza non sono inclusi checkpoint o risposte baseline già calcolati.

## 6. File prodotti dal solver

Per esempio, il bending baseline usa:

```text
output/bending_lagrangeL9_14domains_FEM10/
  bridge_bending_lagrangeL9_14domains_FEM10_eq1.cuf.npz
  ... eq2–eq5 ...
  response_eq1.txt
  ... eq2–eq5 ...
```

La torsione usa nomi analoghi con `torsion`. Il core può inoltre scrivere `diagnostics/kkt_checkpoint/` relativamente alla directory corrente: sono diagnostici di esecuzione, non input del pacchetto.

## 7. Postprocessing

```bash
bash plot_traverse.sh bending 1
bash plot_traverse.sh torsion 1
```

Il launcher verifica l'esistenza del checkpoint e richiama il tool di plotting del repository con la geometria L9 corretta. La galleria completa non è stata generata durante questa preparazione.

Nel repository corrente il checkpoint contiene il campo cinematico compilato. Le tensioni sono ricostruite con **epsilon dal checkpoint e C da CSF**. Non usare un vecchio checkpoint della base globale con la nuova geometria L9. Non attribuire al vuoto centrale una risposta materiale solo perché una funzione restituisce zero fuori dominio.

## 8. Controlli scientifici ancora da eseguire

1. Convergenza della quadratura sui quadrilateri distorti.
2. Convergenza longitudinale e sensibilità a MITC.
3. Raffinamento della partizione L9, soprattutto negli spessori e presso gli spigoli rientranti.
4. Sensibilità alla scala e al numero di passaggi di equilibration.
5. Confronto su punti fisici comuni con un riferimento indipendente; per le tensioni specificare il lato alle interfacce.

Il completamento del pacchetto e i test di implementazione non sostituiscono questi controlli.
