"""
Seeder libreria esercizi PT — 280+ esercizi divisi per tipologia e livello.
Esegui con: python seed_esercizi.py
"""
import sqlite3
from datetime import datetime

DB_PATH = "ironman.db"

ESERCIZI = [
    # ──────────────────────────────────────────────────────────────
    # FORZA - Principiante
    # ──────────────────────────────────────────────────────────────
    ("Push-up sulle ginocchia", "Piegamento sulle braccia con le ginocchia a terra. Mantieni il corpo allineato dalla testa alle ginocchia.", "Forza", "Principiante", "Pettorali, Tricipiti, Deltoidi anteriori", "Variante facilitata del push-up classico. Ideale per costruire la forza di base."),
    ("Squat a corpo libero", "Piedi larghezza spalle, scendi fino a quando le cosce sono parallele al suolo, schiena neutra.", "Forza", "Principiante", "Quadricipiti, Glutei, Femorali, Lombari", "Esercizio fondamentale per la forza degli arti inferiori. Controlla la discesa."),
    ("Plank isometrico", "Posizione di piegamento sulle braccia tenuta staticamente. Contrai il core e mantieni il corpo dritto.", "Forza", "Principiante", "Core, Retto addominale, Trasverso, Deltoidi, Glutei", "Mantieni la posizione per 20-60 secondi. Non lasciar cadere i fianchi."),
    ("Ponte glutei", "Sdraiato sulla schiena, piedi a terra vicino ai glutei, solleva il bacino fino alla posizione di plank rovesciato.", "Forza", "Principiante", "Glutei, Femorali, Lombari, Core", "Stringi i glutei in alto e abbassa lentamente. Ottimo per attivare i glutei."),
    ("Wall sit", "Schiena al muro, scendi fino ad avere le cosce parallele al suolo e mantieni la posizione.", "Forza", "Principiante", "Quadricipiti, Glutei, Polpacci", "Esercizio isometrico. Inizia con 20-30 secondi e aumenta progressivamente."),
    ("Superman", "Sdraiato a pancia in giù, solleva contemporaneamente braccia e gambe pochi centimetri da terra.", "Forza", "Principiante", "Lombari, Glutei, Romboidi, Deltoidi posteriori", "Tieni la posizione 2-3 secondi in alto. Ideale per il rinforzo della catena posteriore."),
    ("Bird-dog", "In quadrupedia, estendi contemporaneamente il braccio sinistro e la gamba destra, poi alterna.", "Forza", "Principiante", "Core, Lombari, Glutei, Deltoidi", "Mantieni il bacino stabile, non ruotare. Esecuzione lenta e controllata."),
    ("Dead bug", "Sdraiato sulla schiena, braccia verso il soffitto e gambe a 90°, abbassa alternativamente braccio e gamba opposta.", "Forza", "Principiante", "Core, Trasverso addominale, Flessori anca", "Premi la schiena bassa sul pavimento durante tutto il movimento."),
    ("Step-up su gradino", "Sali su un gradino o rialzo con un piede alla volta, raddrizza completamente la gamba e scendi.", "Forza", "Principiante", "Quadricipiti, Glutei, Femorali, Polpacci", "Controlla la discesa. Varia l'altezza del gradino per aumentare il difficoltà."),
    ("Affondi statici", "Da in piedi, fai un passo in avanti e scendi fino a quasi toccare il ginocchio posteriore a terra.", "Forza", "Principiante", "Quadricipiti, Glutei, Femorali, Polpacci", "Tieni il busto eretto. Il ginocchio anteriore non deve superare la punta del piede."),
    ("Calf raise in piedi", "Rialzati sulle punte dei piedi, tieni la posizione un secondo, poi abbassa lentamente.", "Forza", "Principiante", "Gastrocnemio, Soleo", "Esegui su un gradino per maggiore escursione di movimento. Usa un appoggio se necessario."),
    ("Hip thrust a corpo libero", "Seduto a terra con spalle al bordo del divano, piedi a terra, solleva i fianchi fino all'allineamento.", "Forza", "Principiante", "Glutei grandi, Femorali, Core", "Spingi con i talloni e stringi i glutei in alto. Mantieni 1-2 secondi al top."),
    ("Crunch addominale", "Sdraiato sulla schiena, mani dietro la nuca, solleva le spalle dal pavimento contraendo gli addominali.", "Forza", "Principiante", "Retto addominale, Obliqui", "Non tirare il collo con le mani. Movimento breve e controllato."),
    ("Crunch obliquo", "Come il crunch, ma ruota il busto portando il gomito verso il ginocchio opposto.", "Forza", "Principiante", "Obliqui, Retto addominale", "Alterna i lati. Mantieni i piedi fermi e il collo rilassato."),
    ("Side plank", "Plank laterale: appoggiati su un avambraccio e il lato del piede, corpo dritto come un'asse.", "Forza", "Principiante", "Obliqui, Quadrato dei lombi, Abduttori", "Mantieni i fianchi sollevati. Variante facilitata: ginocchio a terra."),
    ("Hollow body hold", "Sdraiato sulla schiena, braccia sopra la testa, solleva leggermente gambe e spalle dal pavimento.", "Forza", "Principiante", "Core, Retto addominale, Flessori anca", "Schiaccia la zona lombare a terra. Respira normalmente durante il mantenimento."),
    ("Glute kickback con elastico", "In quadrupedia, con elastico alle caviglie, porta il tallone verso il soffitto tenendo il ginocchio a 90°.", "Forza", "Principiante", "Glutei, Femorali", "Contrai il gluteo in alto. Non inarcare eccessivamente la schiena."),
    ("Tricipite dip su sedia", "Mani sul bordo di una sedia dietro di te, piedi a terra, scendi piegando i gomiti fino a 90° e risali.", "Forza", "Principiante", "Tricipiti, Deltoidi anteriori, Pettorali inferiori", "Tieni la schiena vicina alla sedia. Non scendere oltre i 90° per proteggere le spalle."),
    ("Incline push-up", "Piegamenti con le mani su una superficie elevata (piano, muretto). Riduce il peso corporeo da spingere.", "Forza", "Principiante", "Pettorali, Tricipiti, Deltoidi", "Più alta la superficie, più facile. Utile come progressione verso il push-up normale."),
    ("Pike push-up", "Da posizione plank, porta i fianchi in alto formando una V capovolta, poi piega i gomiti portando la testa verso il suolo.", "Forza", "Principiante", "Deltoidi, Tricipiti, Trapezio", "Ottimo per sviluppare la forza delle spalle. Scendi lentamente controllando il movimento."),
    ("Shoulder tap in plank", "In posizione di push-up, alterna il tocco della spalla opposta senza ruotare il bacino.", "Forza", "Principiante", "Core, Deltoidi, Tricipiti", "Mantieni il core contratto e i fianchi stabili. Rallenta il movimento."),
    ("Row con elastico seduto", "Seduto per terra o su una sedia, elastico attorno ai piedi, porta i gomiti indietro come un rematore.", "Forza", "Principiante", "Dorsali, Romboidi, Bicipiti, Trapezio medio", "Schiaccia le scapole insieme a fine movimento. Schiena diritta durante tutta l'esecuzione."),
    ("Bicep curl con elastico", "In piedi, elastico sotto i piedi, porta le mani verso le spalle piegando i gomiti.", "Forza", "Principiante", "Bicipiti, Brachiale", "Tieni i gomiti vicino al corpo. Abbassa lentamente sotto tensione."),
    ("Tricipite overhead con elastico", "Elastico sotto un piede, porta le mani sopra la testa ed estendi le braccia verso il soffitto.", "Forza", "Principiante", "Tricipiti, Lunga testa tricipite", "Tieni i gomiti vicini alle orecchie. Abbassa lentamente."),
    ("Reverse crunch", "Sdraiato sulla schiena, porta le ginocchia al petto sollevando i fianchi dal pavimento.", "Forza", "Principiante", "Retto addominale inferiore, Flessori anca", "Usa gli addominali, non lo slancio. Torna giù lentamente."),
    ("Donkey kick", "In quadrupedia, porta il tallone verso il soffitto tenendo il ginocchio piegato a 90°.", "Forza", "Principiante", "Glutei, Femorali", "Contrai il gluteo al punto più alto. Mantieni il bacino stabile senza ruotarlo."),
    ("Rotazione spalla con elastico", "In piedi, braccio a 90°, elastico attorno al polso, ruota avambraccio verso l'esterno.", "Forza", "Principiante", "Cuffia dei rotatori, Sovraspinato, Infraspinato", "Movimento piccolo e controllato. Fondamentale per la salute della spalla."),
    ("Wall push (spinta al muro)", "In piedi di fronte al muro, appoggia le mani e spingi come se volessi spostarlo. Isometrico.", "Forza", "Principiante", "Pettorali, Tricipiti, Deltoidi", "Ottimo per iniziare a costruire la forza di spinta. Mantieni 10-20 secondi."),
    ("Squat isometrico al muro", "Come il wall sit: scendi a 90° contro il muro e tieni la posizione.", "Forza", "Principiante", "Quadricipiti, Glutei", "Variante del wall sit con angolo specifico. Controlla la respirazione."),
    ("Good morning a corpo libero", "In piedi, mani dietro la nuca, inclinati in avanti mantenendo la schiena diritta, poi torna su.", "Forza", "Principiante", "Femorali, Glutei, Lombari", "Mantieni le ginocchia leggermente piegate. Senti lo stiramento nei femorali."),

    # ──────────────────────────────────────────────────────────────
    # FORZA - Intermedio
    # ──────────────────────────────────────────────────────────────
    ("Push-up standard", "Piegamento sulle braccia classico: corpo dritto dalla testa ai piedi, scendi fino al petto quasi a toccare terra.", "Forza", "Intermedio", "Pettorali, Tricipiti, Deltoidi anteriori, Core", "Mantieni il core contratto. Varia la larghezza delle mani per colpire muscoli diversi."),
    ("Push-up a diamante", "Mani vicine formando un triangolo/diamante sotto il petto. Attiva maggiormente i tricipiti.", "Forza", "Intermedio", "Tricipiti, Pettorali interni, Deltoidi", "Difficile: la tenuta del core è cruciale. Tieni i gomiti vicini al corpo."),
    ("Squat con bilanciere (back squat)", "Bilanciere sulle spalle, scendi fino a cosce parallele o sotto, schiena neutra, risali spingendo dai talloni.", "Forza", "Intermedio", "Quadricipiti, Glutei, Femorali, Lombari, Core", "Il re degli esercizi per le gambe. Sblocca la mobilità delle caviglie prima di aggiungere carico."),
    ("Stacco da terra (deadlift)", "Bilanciere a terra, impugna larghezza spalle, schiena piatta, solleva il bilanciere fino a stazione eretta.", "Forza", "Intermedio", "Lombari, Glutei, Femorali, Trapezio, Dorsali, Core", "Uno degli esercizi più efficaci. Non arrotondare la schiena. Il bilanciere resta vicino al corpo."),
    ("Panca piana con bilanciere", "Sdraiato su panca, bilanciere alla larghezza delle spalle, abbassa al petto e risali.", "Forza", "Intermedio", "Pettorali, Tricipiti, Deltoidi anteriori", "Arco naturale della schiena. I piedi a terra. Non rimbalzare il bilanciere sul petto."),
    ("Trazioni alla sbarra (pull-up)", "Appeso alla sbarra con presa prona, porta il mento sopra la sbarra senza dondolare.", "Forza", "Intermedio", "Dorsali, Bicipiti, Romboidi, Trapezio medio", "Esercizio a corpo libero per eccellenza. Usa elastico di assistenza se necessario."),
    ("Chin-up", "Come pull-up ma con presa supina (palmi verso di te). Coinvolge maggiormente i bicipiti.", "Forza", "Intermedio", "Bicipiti, Dorsali, Romboidi", "Spesso più facile del pull-up per il maggior coinvolgimento dei bicipiti."),
    ("Dip alle parallele", "Appeso alle parallele, abbassa il corpo piegando i gomiti fino a 90°, risali.", "Forza", "Intermedio", "Pettorali, Tricipiti, Deltoidi anteriori", "Inclina leggermente il busto in avanti per colpire più i pettorali. Proteggere le spalle."),
    ("Bulgarian split squat", "Piede posteriore su una panca, scendi sulla gamba anteriore fino al ginocchio quasi a terra.", "Forza", "Intermedio", "Quadricipiti, Glutei, Femorali, Flessori anca", "Uno degli esercizi unilaterali più efficaci. Richiede equilibrio e mobilità dei flessori anca."),
    ("Romanian deadlift", "In piedi con bilanciere o manubri, inclina il busto in avanti mantenendo le gambe semi-tese, senti il allungamento dei femorali.", "Forza", "Intermedio", "Femorali, Glutei, Lombari", "Non è il classico stacco: le ginocchia rimangono quasi tese. Senti lo stretch nei femorali."),
    ("Overhead press con bilanciere", "In piedi o seduto, bilanciere all'altezza delle clavicole, premi sopra la testa.", "Forza", "Intermedio", "Deltoidi, Tricipiti, Trapezio superiore, Core", "Non inarcare la schiena. Coinvolge il core come stabilizzatore. Uno dei fondamentali."),
    ("Pendlay row", "Bilanciere a terra, impugna e tira verso l'ombelico in modo esplosivo, poi riappoggia a terra.", "Forza", "Intermedio", "Dorsali, Romboidi, Trapezio, Bicipiti, Lombari", "Ogni ripetizione parte da terra. Mantiene la tensione del core e rafforza la schiena."),
    ("Hip thrust con bilanciere", "Spalle su panca, bilanciere sui fianchi, spingi il bacino verso l'alto contando i glutei.", "Forza", "Intermedio", "Glutei grandi, Femorali, Core", "Esercizio specifico per massimizzare l'ipertrofia dei glutei. Usa pad per il comfort."),
    ("Affondi camminate con manubri", "Alternando le gambe, fai un passo in avanti in affondo, poi avanza con l'altra gamba.", "Forza", "Intermedio", "Quadricipiti, Glutei, Femorali, Polpacci, Core", "Varia la frequenza cardiaca. Ottimo per la forza funzionale e l'equilibrio."),
    ("Goblet squat con kettlebell", "Tieni il kettlebell con entrambe le mani al petto, scendi in squat profondo.", "Forza", "Intermedio", "Quadricipiti, Glutei, Core, Flessori anca", "Il peso frontale aiuta a mantenere la schiena verticale. Ottimo per apprendere lo squat."),
    ("Rematore con manubrio", "Un ginocchio e una mano sulla panca, tira il manubrio verso il fianco come aprire un cassetto.", "Forza", "Intermedio", "Dorsali, Romboidi, Bicipiti, Trapezio", "Porta il gomito indietro e in alto. Tieni la schiena parallela al suolo."),
    ("Military press con manubri", "Seduto o in piedi, manubri alle spalle, premi sopra la testa.", "Forza", "Intermedio", "Deltoidi, Tricipiti, Trapezio superiore", "Permette un range di movimento più naturale rispetto al bilanciere."),
    ("Curl alternato con manubri", "In piedi, alterna il curl di ogni braccio ruotando il polso verso l'alto (supinazione).", "Forza", "Intermedio", "Bicipiti, Brachioradiale", "La supinazione massimizza il lavoro del bicipite. Tieni i gomiti fermi."),
    ("Skull crusher", "Sdraiato su panca, bilanciere EZ o manubri sopra la testa, abbassa verso la fronte piegando i gomiti.", "Forza", "Intermedio", "Tricipiti (tutte e tre le teste)", "Tieni i gomiti fermi puntati verso il soffitto. Controlla la fase negativa."),
    ("Leg press", "Seduto al macchinario, piedi sulla piattaforma, spingi distendendo le gambe senza bloccare le ginocchia.", "Forza", "Intermedio", "Quadricipiti, Glutei, Femorali", "Varia la posizione dei piedi per colpire aree diverse. Non bloccare mai le ginocchia."),
    ("Leg curl", "Sdraiato sul macchinario, porta i talloni verso i glutei contraendo i femorali.", "Forza", "Intermedio", "Femorali, Gastrocnemio (parziale)", "Isola i femorali efficacemente. Abbassa lentamente. Sedi e sdraiato hanno pattern diversi."),
    ("Leg extension", "Seduto al macchinario, estendi le gambe verso l'alto fino a quasi bloccare le ginocchia.", "Forza", "Intermedio", "Quadricipiti", "Utile per isolare i quad. Non bloccare le ginocchia in estensione. Abbassa controllato."),
    ("Lat pulldown al cavo", "Seduto al cavo alto, tira la barra verso il petto toccando le clavicole.", "Forza", "Intermedio", "Dorsali, Bicipiti, Romboidi, Trapezio medio", "Variante più sicura delle trazioni. Presa prona, presa supina o neutrale modificano il focus."),
    ("Cable row", "Seduto al cavo basso, tira l'impugnatura verso l'ombelico mantenendo la schiena diritta.", "Forza", "Intermedio", "Dorsali, Romboidi, Bicipiti, Trapezio", "Schiena verticale, non oscillare. Porta le scapole insieme a fine movimento."),
    ("Face pull", "Al cavo alto, tira l'impugnatura verso il viso allargando i gomiti, come posizione di arrow.", "Forza", "Intermedio", "Deltoidi posteriori, Cuffia rotatori, Romboidi, Trapezio", "Essenziale per la salute delle spalle. Controbilancia il lavoro di spinta."),
    ("Arnold press", "Da posizione di curl, ruota le mani verso l'esterno mentre premi verso il soffitto.", "Forza", "Intermedio", "Deltoidi (tutte tre le teste), Tricipiti", "Copre tutto il range di rotazione della spalla. Movimento fluido."),
    ("Alzata laterale con manubri", "In piedi, alza i manubri di lato fino all'altezza delle spalle, con leggera rotazione del mignolo.", "Forza", "Intermedio", "Deltoidi laterali", "Fondamentale per le spalle larghe. Usa carichi moderati e ottima tecnica."),
    ("Alzata frontale con manubri", "In piedi, alza i manubri davanti a te fino all'altezza delle spalle, braccia quasi tese.", "Forza", "Intermedio", "Deltoidi anteriori, Trapezio", "Non oscillare il busto. Abbassa lentamente per mantenere la tensione."),
    ("Reverse fly con manubri", "Busto inclinato a 45°, alza i manubri di lato portando le scapole insieme.", "Forza", "Intermedio", "Deltoidi posteriori, Romboidi, Trapezio medio", "Peso leggero e alta qualità di esecuzione. Essenziale per la postura."),
    ("Single-leg Romanian deadlift", "Su una gamba sola, inclinati in avanti abbassando il manubrio verso il suolo mantenendo la schiena piatta.", "Forza", "Intermedio", "Femorali, Glutei, Core, Stabilizzatori caviglia", "Richiede equilibrio e forza unilaterale. Eccellente per trovare e correggere le asimmetrie."),
    ("Panca inclinata con manubri", "Su panca inclinata 30-45°, premi i manubri verso il soffitto.", "Forza", "Intermedio", "Pettorali superiori, Deltoidi anteriori, Tricipiti", "L'inclinazione sposta il lavoro verso la testa clavicolare del pettorale."),
    ("Panca declinata con manubri", "Su panca declinata, premi i manubri verso l'alto.", "Forza", "Intermedio", "Pettorali inferiori, Tricipiti", "L'inclinazione negativa coinvolge la porzione sternale inferiore del pettorale."),
    ("Plank con alzata alternata", "Da posizione plank, alza alternativamente le braccia o le gambe senza far ruotare il bacino.", "Forza", "Intermedio", "Core, Spalle, Stabilizzatori colonna", "Progresso del plank classico. Richiede maggior controllo del core e dell'equilibrio."),
    ("Hack squat", "Con bilanciere dietro le gambe o al macchinario specifico, squat con enfasi sui quadricipiti.", "Forza", "Intermedio", "Quadricipiti, Glutei, Femorali", "Posizione dei piedi più in avanti rispetto allo squat classico. Quadricipiti più coinvolti."),
    ("Sumo squat con kettlebell", "Piedi aperti con punte verso l'esterno, kettlebell tra le gambe, scendi in squat profondo.", "Forza", "Intermedio", "Adduttori, Quadricipiti, Glutei, Femorali", "La posizione sumo coinvolge maggiormente gli adduttori rispetto allo squat normale."),

    # ──────────────────────────────────────────────────────────────
    # FORZA - Avanzato
    # ──────────────────────────────────────────────────────────────
    ("Squat frontale (front squat)", "Bilanciere appoggiato sulle clavicole, gomiti alti, scendi in squat profondo.", "Forza", "Avanzato", "Quadricipiti, Core, Glutei, Femorali", "Richiede elevata mobilità di caviglie, fianchi e spalle. Bilanciere più verticale rispetto al back squat."),
    ("Pistol squat", "Squat su una gamba sola, portando l'altra gamba tesa in avanti, scendi fino al pavimento.", "Forza", "Avanzato", "Quadricipiti, Glutei, Core, Stabilizzatori caviglia", "Uno degli esercizi a corpo libero più difficili. Richiede forza, equilibrio e mobilità."),
    ("Dragon flag", "Appeso a una panca, mantieni il corpo dritto dal collo ai piedi e abbassalo verso il pavimento.", "Forza", "Avanzato", "Core, Retto addominale, Obliqui, Flessori anca, Dorsali", "Reso famoso da Bruce Lee. Costruzione progressiva: inizia con leg lowering."),
    ("Handstand push-up", "In verticale contro il muro, abbassa la testa verso il pavimento e risali.", "Forza", "Avanzato", "Deltoidi, Tricipiti, Trapezio, Core", "Richiede equilibrio in verticale. Progressione: pike push-up → decline push-up → handstand push-up."),
    ("Muscle-up alla sbarra", "Da posizione appesa, esegui una trazione esplosiva e transiziona oltre la sbarra estendendo le braccia.", "Forza", "Avanzato", "Dorsali, Bicipiti, Pettorali, Tricipiti, Core", "Richiede timing, esplosività e forza. Uno dei traguardi nella calisthenics."),
    ("L-sit", "Appeso alle parallele o al pavimento, tieni le gambe tese orizzontali contraendo il core.", "Forza", "Avanzato", "Core, Flessori anca, Tricipiti, Deltoidi", "Richiede forza dei flessori anca e del core. Progressione: tucked L-sit → L-sit."),
    ("Stacco sumo pesante", "Posizione sumo con piedi aperti, mani dentro le gambe, schiena piatta, solleva il massimo.", "Forza", "Avanzato", "Adduttori, Glutei, Femorali, Lombari, Core", "Meccanicamente vantaggioso per molti atleti. Permette di sollevare carichi maggiori."),
    ("Clean & Jerk", "Solleva il bilanciere da terra fino alle spalle (clean), poi premi sopra la testa (jerk).", "Forza", "Avanzato", "Corpo intero: gambe, schiena, spalle, core", "Movimento olimpico che richiede potenza, coordinazione e tecnica avanzata."),
    ("Snatch", "Solleva il bilanciere da terra direttamente sopra la testa in un unico movimento esplosivo.", "Forza", "Avanzato", "Corpo intero: gambe, schiena, spalle, core", "Il più tecnico dei movimenti olimpici. Richiede anni di pratica per padroneggiarlo."),
    ("Thruster", "Squat con bilanciere sulle clavicole, sollevati e premi il bilanciere sopra la testa in un unico movimento.", "Forza", "Avanzato", "Corpo intero: gambe, spalle, core, tricipiti", "Combinazione di front squat e overhead press. Intenso e metabolicamente impegnativo."),
    ("Power clean", "Versione potenza del clean: solleva il bilanciere esplosivamente fino alle spalle senza scendere in squat.", "Forza", "Avanzato", "Corpo intero: gambe, schiena, trapezio, spalle", "Base per apprendere il clean olimpico. Sviluppa potenza esplosiva."),
    ("Good morning con bilanciere", "Bilanciere sulle spalle, inclinati in avanti mantenendo la schiena piatta, poi torna in posizione.", "Forza", "Avanzato", "Femorali, Lombari, Glutei", "Carica la catena posteriore in modo unico. Pericoloso con troppo peso: tecnica prima di tutto."),
    ("Nordic hamstring curl", "Inginocchiato con piedi bloccati, abbassa lentamente il busto verso il pavimento controllandoti.", "Forza", "Avanzato", "Femorali (contrazione eccentrica massima)", "Uno degli esercizi più efficaci per la prevenzione degli infortuni ai femorali. Molto intenso."),
    ("Squat olimpico (ATG)", "Squat con bilanciere scendendo il più in basso possibile, superando il parallelo.", "Forza", "Avanzato", "Quadricipiti, Glutei, Femorali, Core", "ATG = Ass To Grass. Richiede mobilità elevata. Molto efficace per lo sviluppo delle gambe."),
    ("One arm push-up", "Piegamento sulle braccia con un braccio solo, l'altro dietro la schiena.", "Forza", "Avanzato", "Pettorali, Tricipiti, Core, Deltoidi", "Richiede enorme forza e controllo del core. Progressione lunga."),
    ("Ring dip", "Dip eseguito sugli anelli da ginnastica. L'instabilità aumenta la difficoltà.", "Forza", "Avanzato", "Pettorali, Tricipiti, Deltoidi, Core", "Gli anelli rendono qualsiasi esercizio più difficile. Braccia tese e anelli verso l'interno in alto."),
    ("Ring muscle-up", "Muscle-up eseguito sugli anelli. Richiede più forza e tecnica del muscle-up alla sbarra.", "Forza", "Avanzato", "Corpo intero: dorsali, pettorali, tricipiti, core", "Pinnacolo della calisthenics. Richiede forza in false grip e transizione fluida."),
    ("Zercher squat", "Bilanciere tenuto nel cavo dei gomiti all'altezza del petto, esegui lo squat.", "Forza", "Avanzato", "Quadricipiti, Core, Dorsali, Bicipiti", "Posizione inusuale che richiede molto core. Utile per atleti di forza atletica."),
    ("Jefferson deadlift", "Una mano davanti e una dietro alle gambe, bilanciere tra le gambe, solleva in posizione asimmetrica.", "Forza", "Avanzato", "Corpo intero, Core con enfasi anti-rotazione", "Esercizio asimmetrico inusuale. Sviluppa forza in piani diversi."),
    ("Panca piana con catene o bande", "Panca piana con catene o bande elastiche agganciate al bilanciere per resistenza variabile.", "Forza", "Avanzato", "Pettorali, Tricipiti, Deltoidi", "Le catene/bande aumentano la resistenza nel punto di forza dell'esercizio. Metodo usato nel powerlifting."),

    # ──────────────────────────────────────────────────────────────
    # CARDIO - Principiante
    # ──────────────────────────────────────────────────────────────
    ("Marcia sul posto", "Marcia in posizione alzando le ginocchia alternativamente all'altezza dei fianchi.", "Cardio", "Principiante", "Quadricipiti, Flessori anca, Core", "Ottimo riscaldamento. Mantieni il ritmo costante e il core leggermente contratto."),
    ("Jumping jack", "Da posizione eretta, salta aprendo gambe e braccia, poi torna. Movimento coordinato.", "Cardio", "Principiante", "Corpo intero, Abduttori, Spalle", "Esercizio cardio classico. Inizia lento e aumenta il ritmo gradualmente."),
    ("Step-up aerobico", "Sali e scendi da un rialzo alternando il piede che guida. Mantieni un ritmo moderato.", "Cardio", "Principiante", "Quadricipiti, Glutei, Polpacci", "Cardio a basso impatto. Aumenta l'altezza del rialzo per intensificare."),
    ("High knee", "Corri sul posto portando le ginocchia all'altezza dei fianchi ad ogni passo.", "Cardio", "Principiante", "Flessori anca, Quadricipiti, Core", "Coordina il movimento delle braccia opposto alle gambe. Busto eretto."),
    ("Butt kick", "Corri sul posto portando i talloni verso i glutei ad ogni passo.", "Cardio", "Principiante", "Femorali, Polpacci", "Tieni le cosce quasi verticali. Ottimo per riscaldare i femorali."),
    ("Lateral shuffle", "Sposta lateralmente i piedi rapidamente tenendo le ginocchia leggermente piegate.", "Cardio", "Principiante", "Quadricipiti, Abduttori, Polpacci", "Posizione bassa atletica. Utile per chi pratica sport di squadra."),
    ("Side step touch", "Fai un passo laterale e porta il piede opposto a toccare, alterna i lati.", "Cardio", "Principiante", "Abduttori, Adduttori, Quadricipiti", "Cardio a basso impatto ideale per chi inizia. Aumenta il passo per intensificare."),
    ("Low impact burpee", "Squat, appoggiate le mani a terra, cammina i piedi indietro e in avanti, risali.", "Cardio", "Principiante", "Corpo intero", "Variante del burpee senza salti, ottima per chi ha problemi alle articolazioni."),
    ("Touchdown squat", "Squat dove le mani toccano il pavimento in basso e si alzano sopra la testa in piedi.", "Cardio", "Principiante", "Quadricipiti, Glutei, Spalle, Core", "Aggiunge mobilità e cardio allo squat. Fluido e ritmato."),
    ("Punching in aria (shadow boxing)", "Pugni alternati in avanti, laterali, a uncino, mantenendo una posizione atletica.", "Cardio", "Principiante", "Spalle, Braccia, Core, Gambe", "Divertente e ottimo per il cardio. Mantieni i pugni davanti al viso in guardia."),
    ("Toe tap su step", "Toca alternativamente la punta del piede su un rialzo basso, come salire la scala velocemente.", "Cardio", "Principiante", "Polpacci, Quadricipiti, Flessori anca", "Ottimo per il coordinamento e il cardio leggero. Aumenta il ritmo con la pratica."),
    ("Standing bicycle crunch", "In piedi, porta il gomito verso il ginocchio opposto alternando i lati.", "Cardio", "Principiante", "Obliqui, Flessori anca, Core", "Coinvolge sia core che cardio. Movimento ampio e controllato."),
    ("Arm circle cardio", "Braccia tese di lato, fai cerchi di dimensioni crescenti e decrescenti in entrambe le direzioni.", "Cardio", "Principiante", "Deltoidi, Rotatori, Cardio leggero", "Ottimo per il riscaldamento delle spalle e come cardio leggero di recupero."),
    ("Skipping basso", "Corsa sul posto con passi molto leggeri e un tasso di cadenza elevato.", "Cardio", "Principiante", "Polpacci, Quadricipiti, Flessori anca", "Carico molto basso sulle articolazioni. Ottimo per principianti e recupero attivo."),
    ("Crab walk", "In posizione di tavolo rovesciato (mani e piedi a terra, pancia verso l'alto), cammina lateralmente.", "Cardio", "Principiante", "Spalle, Tricipiti, Glutei, Core", "Divertente e multifunzionale. Sviluppa forza delle spalle e mobilità dell'anca."),

    # ──────────────────────────────────────────────────────────────
    # CARDIO - Intermedio
    # ──────────────────────────────────────────────────────────────
    ("Burpee", "Da in piedi, abbassati a terra in posizione plank, fai un push-up, torna in piedi e salta.", "Cardio", "Intermedio", "Corpo intero: pettorali, core, gambe, cardio", "Uno degli esercizi più completi. Varia la velocità e il numero di ripetizioni."),
    ("Mountain climber", "In posizione plank, porta alternativamente le ginocchia verso il petto in modo rapido.", "Cardio", "Intermedio", "Core, Flessori anca, Spalle, Cardio", "Mantieni i fianchi bassi e il core contratto. Aumenta la velocità per intensificare."),
    ("Jump squat", "Squat normale, poi esplodi verso l'alto saltando, atterra morbido riprendendo lo squat.", "Cardio", "Intermedio", "Quadricipiti, Glutei, Polpacci, Cardio", "L'atterraggio morbido è fondamentale. Non fare troppi in serie se le ginocchia ti danno fastidio."),
    ("Box jump", "Salta su una box o rialzo, atterra morbido con le ginocchia piegate, scendi cammina.", "Cardio", "Intermedio", "Quadricipiti, Glutei, Polpacci, Cardio", "L'altezza della box determina la difficoltà. Scendi sempre camminando, mai saltando."),
    ("Salto con la corda", "Salta la corda con entrambi i piedi o alternando, mantenendo un ritmo costante.", "Cardio", "Intermedio", "Polpacci, Coordinazione, Cardio, Polsi", "Eccellente cardio. Inizia con saltelli semplici, poi aggiungi varianti."),
    ("Sprint sul posto", "Corri sul posto il più veloce possibile per 10-30 secondi, poi recupera.", "Cardio", "Intermedio", "Quadricipiti, Femorali, Polpacci, Core, Cardio", "HIIT efficace. Alterna sprint e recupero. Busto leggermente inclinato in avanti."),
    ("Skater jump", "Salta lateralmente atterrando su un piede solo, porta il piede opposto dietro come uno skater.", "Cardio", "Intermedio", "Abduttori, Glutei, Quadricipiti, Equilibrio, Cardio", "Ottimo per atletismo laterale e coordinazione. Lunghezza del salto determina l'intensità."),
    ("Plyo push-up", "Push-up esplosivo: spingi così forte che le mani si staccano dal suolo.", "Cardio", "Intermedio", "Pettorali, Tricipiti, Deltoidi, Potenza esplosiva", "Atterra con le braccia leggermente piegate. Aumenta la potenza della parte superiore."),
    ("Tuck jump", "Salta verso l'alto portando le ginocchia al petto durante il volo.", "Cardio", "Intermedio", "Quadricipiti, Core, Flessori anca, Cardio", "Esplosività massima. Atterraggio morbido con ginocchia piegate."),
    ("Lateral burpee", "Come il burpee ma con un salto laterale al posto del salto verticale.", "Cardio", "Intermedio", "Corpo intero, Abduttori, Cardio", "Aggiunge un piano di movimento diverso al burpee classico. Cambia direzione ogni ripetizione."),
    ("Kettlebell swing", "In piedi, dondola il kettlebell tra le gambe poi proiettalo in avanti all'altezza delle spalle.", "Cardio", "Intermedio", "Glutei, Femorali, Core, Lombari, Cardio", "Non è uno squat, è un hip hinge. Il gluteo è il motore principale. Ottimo condizionamento."),
    ("Battle rope", "Impugna le estremità delle corde e crea onde alternate o simultanee.", "Cardio", "Intermedio", "Spalle, Braccia, Core, Cardio", "Alta intensità in breve tempo. Varia il pattern di movimento (onde, cerchi, slam)."),
    ("Broad jump", "Salta il più lontano possibile orizzontalmente, atterra morbido con le ginocchia piegate.", "Cardio", "Intermedio", "Quadricipiti, Glutei, Polpacci, Potenza", "Misura la potenza orizzontale. Ottimo nell'allenamento atletico."),
    ("Stair climbing", "Sali le scale rapidamente, scendi camminando. Intervalla sprint e recupero.", "Cardio", "Intermedio", "Quadricipiti, Glutei, Polpacci, Cardio", "Sfrutta le scale dove disponibili. Intensità alta senza impatto del salto."),
    ("Rowing ergometro", "Vogata su ergometro: spinge le gambe, poi la schiena, poi le braccia. Sequenza precisa.", "Cardio", "Intermedio", "Corpo intero: gambe, schiena, braccia, core", "Uno dei cardio più completi. Impara la tecnica prima di aumentare l'intensità."),

    # ──────────────────────────────────────────────────────────────
    # CARDIO - Avanzato
    # ──────────────────────────────────────────────────────────────
    ("Sprint 40m", "Sprint massimale su 40 metri, poi recupero completo di 2-3 minuti.", "Cardio", "Avanzato", "Quadricipiti, Femorali, Glutei, Polpacci, Core", "Richiede un buon riscaldamento. Sviluppa velocità massima e potenza anaerobica."),
    ("Burpee con trazione", "Burpee completo che include una trazione alla sbarra al momento del salto.", "Cardio", "Avanzato", "Corpo intero: dorsali, pettorali, gambe, core", "Versione avanzata del burpee. Intensissimo. Usato nei CrossFit WOD."),
    ("Double under", "Salto con la corda dove la corda passa due volte sotto i piedi per ogni salto.", "Cardio", "Avanzato", "Polpacci, Coordinazione, Cardio ad alta intensità", "Richiede timing preciso e polsi veloci. Progressione: single under → double under."),
    ("Assault bike sprint", "Sprint massimale su bike con resistenza ad aria, spingendo anche con le braccia.", "Cardio", "Avanzato", "Corpo intero: gambe, braccia, core, cardio massimale", "Uno degli strumenti cardio più intensi. Anche 10-15 secondi sono molto impegnativi."),
    ("Wall ball", "Squat con palla medica, al salire lancia la palla verso un bersaglio in alto, riprendi.", "Cardio", "Avanzato", "Quadricipiti, Glutei, Spalle, Core, Cardio", "Classico esercizio CrossFit. Coordinazione tra squat e lancio. 20 rep consecutive sono brutali."),
    ("Barbell complex", "Sequenza di esercizi con il bilanciere senza mai appoggiarlo: stacco, clean, front squat, press, etc.", "Cardio", "Avanzato", "Corpo intero, Condizionamento metabolico", "Il peso non si posa mai. Alta intensità metabolica. Richiede ottima tecnica per tutti i movimenti."),
    ("Thruster AMRAP", "Quanti più thruster possibili in un tempo dato (AMRAP = As Many Reps As Possible).", "Cardio", "Avanzato", "Corpo intero: gambe, spalle, core", "Protocollo ad alta intensità. Combina forza e cardio in modo devastante."),
    ("Clean EMOM", "Ogni minuto esegui un numero prestabilito di clean (EMOM = Every Minute On the Minute).", "Cardio", "Avanzato", "Corpo intero, Potenza, Condizionamento", "Il recupero è il tempo che avanza nel minuto. Aumenta le ripetizioni o il peso."),
    ("Man maker", "Con manubri: push-up, row dx, row sx, jump in squat, shoulder press. Tutto di fila.", "Cardio", "Avanzato", "Corpo intero, Condizionamento metabolico totale", "Uno degli esercizi più completi e impegnativi. Richiede coordinazione e forza generalizzata."),
    ("Sled push pesante", "Spingi la slitta con carico pesante per 20-30 metri al massimo della velocità.", "Cardio", "Avanzato", "Quadricipiti, Glutei, Polpacci, Core, Potenza", "Sviluppa potenza orizzontale e condizionamento. Il carico va calibrato sull'obiettivo."),

    # ──────────────────────────────────────────────────────────────
    # MOBILITÀ - Principiante
    # ──────────────────────────────────────────────────────────────
    ("Cat-cow", "In quadrupedia, alterna l'arco della schiena verso l'alto (gatto) e verso il basso (mucca).", "Mobilità", "Principiante", "Colonna vertebrale, Core, Collo", "Esercizio base per la mobilità spinale. Esegui lentamente sincronizzando con il respiro."),
    ("Rotazione cervicale", "Da seduto o in piedi, ruota lentamente la testa da un lato all'altro.", "Mobilità", "Principiante", "Cervicale, Muscoli del collo", "Mai forzare o fare movimenti bruschi. Anche piccoli movimenti sono benefici."),
    ("Circonduzione delle spalle", "Fai cerchi con le spalle: avanti, su, indietro, giù. Poi inverti.", "Mobilità", "Principiante", "Spalle, Trapezio superiore, Cuffia rotatori", "Ottimo per sciogliere le tensioni delle spalle dopo lunghe ore seduti."),
    ("Hip circle", "In piedi, mani sui fianchi, fai grandi cerchi con il bacino in entrambe le direzioni.", "Mobilità", "Principiante", "Flessori anca, Abduttori, Adduttori, Lombari", "Mobilizza l'articolazione dell'anca in tutti i piani. Cerchi ampi e fluidi."),
    ("Knee hug", "In piedi o sdraiato, porta le ginocchia al petto abbracciandole con le mani.", "Mobilità", "Principiante", "Lombari, Glutei, Flessori anca", "Semplice ma efficace per la zona lombare. Mantieni 5-10 secondi per lato."),
    ("Thread the needle", "In quadrupedia, porta un braccio sotto il corpo ruotando la colonna toracica.", "Mobilità", "Principiante", "Colonna toracica, Spalle, Romboidi", "Ottimo per la rotazione toracica. Mantieni il bacino stabile durante il movimento."),
    ("Ankle circle", "Seduto o in piedi su un piede, ruota la caviglia in cerchi ampi in entrambe le direzioni.", "Mobilità", "Principiante", "Caviglia, Tendine d'Achille, Polpaccio", "Fondamentale per chi pratica sport. Previene storte e migliora la propriocezione."),
    ("Wrist circle", "Con i pugni chiusi, ruota i polsi in cerchi in entrambe le direzioni.", "Mobilità", "Principiante", "Polso, Avambraccio, Piccoli muscoli della mano", "Fondamentale prima di esercizi di presa o con il peso sulle mani."),
    ("Child's pose attiva", "Da inginocchiato, stendi le braccia in avanti sul pavimento e lascia cadere il busto.", "Mobilità", "Principiante", "Lombari, Latissimus, Spalle, Flessori anca", "Respiraci dentro: ogni espirazione aumenta l'allungamento. Mantieni 30-60 secondi."),
    ("Leg swing frontale", "Appoggiato a un muro, dondola la gamba avanti e indietro in modo rilassato.", "Mobilità", "Principiante", "Femorali, Flessori anca, Glutei", "Dondolamento balistico: non forzare. Aumenta gradualmente l'ampiezza."),
    ("Leg swing laterale", "Appoggiato a un muro, dondola la gamba di lato in entrambe le direzioni.", "Mobilità", "Principiante", "Abduttori, Adduttori, Tensore della fascia lata", "Mantieni la gamba tesa. Ottimo per aprire i fianchi prima di attività sportive."),
    ("Trunk rotation in piedi", "Piedi larghi, braccia aperte di lato, ruota il busto da un lato all'altro.", "Mobilità", "Principiante", "Colonna vertebrale, Obliqui, Multifidi", "Movimento fluido. Lascia seguire le braccia per inerzia. Ottimo riscaldamento."),
    ("Neck tilt laterale", "Inclina lentamente la testa verso la spalla, mantieni poi cambia lato.", "Mobilità", "Principiante", "Collo, Trapezio superiore, SCM", "Non ruotare, solo inclinare. Mantieni 20-30 secondi per lato."),
    ("Torso rotation da seduto", "Seduto su sedia, ruota il busto tenendoti allo schienale. Movimento lento e progressivo.", "Mobilità", "Principiante", "Colonna toracica, Obliqui, Romboidi", "Utile per chi lavora seduto. Fai 5-10 rotazioni per lato più volte al giorno."),
    ("Toe spread & lift", "Seduto o in piedi, allarga le dita del piede il più possibile, poi arcua il piede.", "Mobilità", "Principiante", "Piede, Flessori/estensori delle dita, Arco plantare", "Migliora la propriocezione del piede. Essenziale per chi indossa scarpe strette."),

    # ──────────────────────────────────────────────────────────────
    # MOBILITÀ - Intermedio
    # ──────────────────────────────────────────────────────────────
    ("World's greatest stretch", "Passo lungo in avanti, mano interna a terra, ruota il busto verso l'alto, poi extend la gamba.", "Mobilità", "Intermedio", "Flessori anca, Colonna toracica, Spalle, Femorali, Caviglie", "Uno degli stretch più completi. Ogni ripetizione lavora su molte aree in sequenza."),
    ("Hip 90/90", "Seduto a terra con entrambe le gambe a 90°, alterna la rotazione interna ed esterna dei fianchi.", "Mobilità", "Intermedio", "Rotatori interni/esterni anca, Abduttori, Adduttori", "Evidenzia le asimmetrie dell'anca. Mantieni il busto eretto. Progressione verso pigeon pose."),
    ("Deep squat hold", "Squat il più profondo possibile, tieni il tallone a terra, mantieni la posizione.", "Mobilità", "Intermedio", "Caviglie, Quadricipiti, Flessori anca, Adduttori, Lombari", "Posizione naturale usata in molte culture. Molti adulti la hanno persa. Da riacquistare."),
    ("Pigeon pose dinamico", "Da posizione pigeon (coscia anteriore a terra), oscilla avanti e indietro aumentando la tensione.", "Mobilità", "Intermedio", "Glutei, Piriforme, Flessori anca, Abduttori", "Versione dinamica del pigeon yoga. Più sicura dello stretch statico prolungato."),
    ("Cossack squat", "Piedi molto larghi, scendi su un lato tenendo l'altra gamba tesa, poi alterna.", "Mobilità", "Intermedio", "Adduttori, Anca, Caviglie, Quadricipiti, Femorali", "Eccellente per la mobilità dei fianchi e degli adduttori. Molto funzionale."),
    ("Jefferson curl", "Con un piccolo peso, curva la colonna vertebra per vertebra verso il basso, poi risali.", "Mobilità", "Intermedio", "Colonna vertebrale, Catena posteriore, Femorali", "Esercizio controverso ma molto efficace se fatto correttamente. Pesi leggeri."),
    ("Couch stretch", "Un piede su una parete/divano dietro di te, in affondo profondo, senti lo stretch del quadricipite.", "Mobilità", "Intermedio", "Flessori anca, Quadricipiti, Rettore femorale", "Contrario della posizione seduta. Fondamentale per chi sta seduto molte ore."),
    ("Ankle dorsiflexion", "Tallone a terra vicino a una parete, porta il ginocchio verso la parete senza alzare il tallone.", "Mobilità", "Intermedio", "Caviglia, Tendine d'Achille, Polpaccio", "Mobilità fondamentale per squat profondi. Misura: distanza piede-parete quando il tallone si alza."),
    ("Pec doorway stretch dinamico", "Appoggia l'avambraccio allo stipite della porta, ruota il corpo lontano. Poi avanza.", "Mobilità", "Intermedio", "Pettorali, Deltoidi anteriori, Bicipiti", "Versione dinamica: avanza un passo per aumentare gradualmente lo stretch."),
    ("Thoracic rotation in quadrupedia", "In quadrupedia, porta una mano dietro la nuca e ruota il gomito verso il soffitto.", "Mobilità", "Intermedio", "Colonna toracica, Romboidi, Rotatori colonna", "Fondamentale per sport e lavoro seduto. Mantieni il bacino fermo mentre ruoti."),
    ("Half-kneeling hip flexor mobilization", "In posizione di affondo basso, oscillante avanti e indietro sul flessore anca posteriore.", "Mobilità", "Intermedio", "Flessori anca, Iliopsoas, Quadricipiti", "Combina mobilità e rinforzo nella stessa posizione. Più efficace dello stretch statico."),
    ("Lat stretch con panca", "In ginocchio davanti a una panca, appoggia i gomiti, abbassa la testa tra le braccia.", "Mobilità", "Intermedio", "Latissimus dorsi, Dorsali, Spalle", "Ottimo per chi ha i dorsali tesi. Respira profondamente e lascia cadere il petto."),

    # ──────────────────────────────────────────────────────────────
    # MOBILITÀ - Avanzato
    # ──────────────────────────────────────────────────────────────
    ("Pancake stretch dinamico", "Seduto con gambe aperte, oscilla lateralmente toccando alternandole le punte dei piedi.", "Mobilità", "Avanzato", "Adduttori, Catena posteriore, Lombari", "Precede lo split laterale. Richiede adduttori molto flessibili."),
    ("Shoulder dislocate con PVC", "Impugna un bastone largo quanto possibile e portalo da davanti a dietro sopra la testa.", "Mobilità", "Avanzato", "Spalle, Pettorali, Cuffia rotatori, Mobilità completa spalla", "Ridurre la larghezza della presa gradualmente. Mai forzare. Ottimo per la salute delle spalle."),
    ("Bridge (wheel pose)", "Sdraiato a terra, mani accanto alle orecchie, spingi verso l'alto in un arco completo.", "Mobilità", "Avanzato", "Colonna vertebrale, Spalle, Flessori anca, Quadricipiti", "Richiede grande mobilità. Progressione: cobra → upward dog → bridge parziale → bridge completo."),
    ("Cossack squat caricato", "Come il cossack squat ma con un kettlebell o manubrio per approfondire il movimento.", "Mobilità", "Avanzato", "Adduttori, Anca, Caviglie, Quadricipiti", "Il peso aiuta il counterbalance. Permette di scendere più in profondità."),
    ("Active straight leg raise", "Sdraiato sulla schiena, solleva una gamba tesa il più in alto possibile usando solo i muscoli.", "Mobilità", "Avanzato", "Femorali, Core, Flessori anca", "Distingue flessibilità passiva da forza attiva. Fondamentale per lo sport."),
    ("Thoracic bridge", "Da piedi larghi, inclinati lateralmente e porta la mano al pavimento ruotando la colonna.", "Mobilità", "Avanzato", "Colonna toracica, Spalle, Laterali tronco", "Movimento tridimensionale avanzato per la mobilità toracica."),
    ("Skin the cat agli anelli", "Appeso agli anelli, ruota le gambe verso il basso e dietro fino alla posizione invertita.", "Mobilità", "Avanzato", "Spalle, Pettorali, Dorsali, Core", "Ottima mobilità delle spalle in trazione. Progressione: parziale → completo."),
    ("Pike stretch progressivo", "Da pike posizione (piedi su rialzo), scendi verso il pavimento cercando di toccarlo con le mani.", "Mobilità", "Avanzato", "Catena posteriore, Femorali, Lombari, Polpacci", "Il rialzo aumenta la tensione. Avanzamento verso il pike con piedi alti."),

    # ──────────────────────────────────────────────────────────────
    # STRETCHING - Principiante
    # ──────────────────────────────────────────────────────────────
    ("Quadricipite stretch in piedi", "In piedi, afferra la caviglia dietro e porta il tallone verso il gluteo.", "Stretching", "Principiante", "Quadricipiti, Rettore femorale", "Tieni un appoggio se necessario. Ginocchia allineate. Mantieni 30 secondi per lato."),
    ("Hamstring stretch seduto", "Seduto con una gamba tesa, inclinati in avanti verso la punta del piede.", "Stretching", "Principiante", "Femorali, Polpaccio, Sciatico", "Non arrotondare la schiena: inclinati dalle anche. Mantieni 30-45 secondi per lato."),
    ("Petto aperto (chest stretch)", "In piedi, interlaccia le dita dietro la schiena e allarga il petto verso l'alto.", "Stretching", "Principiante", "Pettorali, Deltoidi anteriori, Bicipiti", "Apri il petto e guarda verso il soffitto. Counterbalance per chi lavora al computer."),
    ("Tricipite stretch", "Porta un braccio sopra la testa, piegalo dietro la nuca e spingi il gomito con l'altra mano.", "Stretching", "Principiante", "Tricipiti, Lunga testa", "Mantieni 20-30 secondi per lato. Fai attenzione a non forzare il gomito."),
    ("Stretching cervicale laterale", "Inclina la testa verso la spalla e mantieni, poi usa la mano per aggiungere pressione.", "Stretching", "Principiante", "Trapezio superiore, Collo, SCM", "Molto delicato: mai forzare il collo. Perfetto per chi porta tensione nelle spalle."),
    ("Cross-body shoulder stretch", "Porta un braccio teso attraverso il petto e spingi con l'altro braccio verso di te.", "Stretching", "Principiante", "Deltoidi posteriori, Romboidi, Cuffia rotatori", "Mantieni la spalla bassa. 30 secondi per lato. Ottimo dopo il nuoto."),
    ("Butterfly stretch", "Seduto, unisci le piante dei piedi e abbassa le ginocchia verso il pavimento.", "Stretching", "Principiante", "Adduttori, Inguine, Flessori anca", "Puoi spingere dolcemente le ginocchia verso il basso. Schiena diritta."),
    ("Standing calf stretch al muro", "Appoggia il piede al muro o su un gradino, mantieni il tallone a terra e stendi il ginocchio.", "Stretching", "Principiante", "Gastrocnemio, Soleo, Tendine d'Achille", "Due varianti: ginocchio teso (gastroc) e ginocchio piegato (soleo). Entrambi importanti."),
    ("Hip flexor stretch in ginocchio", "Un ginocchio a terra, piede opposto avanti, spingi i fianchi in avanti.", "Stretching", "Principiante", "Iliopsoas, Rettore femorale, Flessori anca", "Non inarcare la schiena. Contrai il gluteo posteriore per intensificare."),
    ("Figura 4 (piriformis stretch)", "Sdraiato, incrocia una caviglia sull'altro ginocchio, abbraccia la coscia e porta le gambe al petto.", "Stretching", "Principiante", "Glutei, Piriforme, Abduttori", "Ottimo per chi soffre di sciatalgia. Mantieni 30-60 secondi per lato."),
    ("Cobra pose", "Sdraiato a pancia in giù, mani accanto al petto, estendi le braccia alzando il busto.", "Stretching", "Principiante", "Lombari, Addominali, Pettorali, Flessori anca", "Non bloccare i gomiti se senti dolore lombare. Versione leggera: sfinge (gomiti a terra)."),
    ("Seated forward fold", "Seduto con gambe tese, inclinati in avanti verso le punte dei piedi.", "Stretching", "Principiante", "Catena posteriore: femorali, lombari, polpacci", "Flessione dal bacino, non dalla schiena. Usa un elastico attorno ai piedi se necessario."),
    ("Standing side stretch", "In piedi, alza un braccio e inclinati di lato, l'altro braccio scorre lungo la coscia.", "Stretching", "Principiante", "Obliqui, Latissimus, Intercostali", "Mantieni 20-30 secondi per lato. Respira nella costola superiore."),
    ("IT band stretch", "In piedi, incrocia una gamba davanti all'altra, inclinati di lato verso la gamba posteriore.", "Stretching", "Principiante", "Tensore della fascia lata, IT band, Glutei", "Difficile da allungare direttamente. Questo angolo è il più efficace. Mantieni 30 secondi."),
    ("Wrist flexors stretch", "Braccio teso davanti, piega indietro la mano verso di te con l'altra mano.", "Stretching", "Principiante", "Flessori del polso, Avambraccio", "Fondamentale per chi usa tastiera e mouse. Mantieni 30 secondi. Fai entrambe le mani."),

    # ──────────────────────────────────────────────────────────────
    # STRETCHING - Intermedio
    # ──────────────────────────────────────────────────────────────
    ("Pigeon pose", "Da posizione plank, porta una gamba piegata davanti e stendi quella posteriore. Abbassa il busto.", "Stretching", "Intermedio", "Glutei, Piriforme, Flessori anca, Abduttori", "Uno degli stretch più intensi per i glutei. Mantieni 1-2 minuti per lato. Respira profondo."),
    ("Lizard stretch", "Dalla posizione di affondo, porta la mano interna a terra, abbassa il ginocchio al suolo.", "Stretching", "Intermedio", "Flessori anca, Quadricipiti, Adduttori anca", "Puoi aggiungere la rotazione toracica per aumentare lo stretch. Molto funzionale."),
    ("Couch stretch approfondita", "Piede su divano/parete dietro, affondo profondo con busto eretto e gluteo contratto.", "Stretching", "Intermedio", "Flessori anca, Rettore femorale, Quadricipiti", "Una delle posizioni più importanti per chi sta seduto. Progressione verso la versione verticale."),
    ("Happy baby (Ananda Balasana)", "Sdraiato sulla schiena, afferra l'esterno dei piedi e porta le ginocchia verso le ascelle.", "Stretching", "Intermedio", "Anca, Glutei, Lombari, Adduttori", "Posizione rilassante. Oscilla dolcemente per massaggiare la schiena."),
    ("Supine twist", "Sdraiato sulla schiena, porta un ginocchio piegato dall'altro lato con la mano opposta.", "Stretching", "Intermedio", "Colonna vertebrale, Glutei, IT band, Obliqui", "Mantieni le spalle a terra. Mantieni 1-2 minuti per lato. Rilassati nella posizione."),
    ("Half-split (Ardha Hanumanasana)", "Da affondo, estendi la gamba anteriore, inclina il busto verso la gamba.", "Stretching", "Intermedio", "Femorali, Polpaccio, Catena posteriore", "Preparazione per lo split completo. Tieni il piede flessato. Mantieni 45-60 secondi."),
    ("Frog stretch", "In quadrupedia, allarga le ginocchia il più possibile e abbassa i fianchi verso il pavimento.", "Stretching", "Intermedio", "Adduttori, Inguine, Capsula articolare anca", "Posizione intensa per gli adduttori. Mantieni 1-2 minuti. Oscilla leggermente."),
    ("Reverse pigeon", "Seduto su una sedia o in piedi, incrocia la caviglia sul ginocchio opposto e abbassa.", "Stretching", "Intermedio", "Glutei, Piriforme, Abduttori", "Versione più accessibile del pigeon. Ottima per chi non può stare a terra."),
    ("Bow pose (Dhanurasana)", "Sdraiato a pancia in giù, afferra le caviglie e solleva il petto e le gambe.", "Stretching", "Intermedio", "Quadricipiti, Pettorali, Addominali, Spalle, Flessori anca", "Apertura profonda dell'intera catena anteriore. Non forzare se senti dolore lombare."),
    ("Sumo stretch profondo", "Piedi larghi con punte verso l'esterno, scendi profondo e spingi le ginocchia verso l'esterno.", "Stretching", "Intermedio", "Adduttori, Inguine, Flessori anca, Glutei", "Usa i gomiti per spingere le ginocchia verso l'esterno. Mantieni la schiena diritta."),
    ("Side-lying quad stretch", "Sdraiato di lato, porta il tallone verso il gluteo con la mano superiore, spingi i fianchi in avanti.", "Stretching", "Intermedio", "Quadricipiti, Flessori anca, Rettore femorale", "Isola il quadricipite meglio dello stretch in piedi. Utile dopo corsa o ciclismo."),

    # ──────────────────────────────────────────────────────────────
    # STRETCHING - Avanzato
    # ──────────────────────────────────────────────────────────────
    ("Full split (Hanumanasana)", "Gambe in linea retta davanti e dietro, abbassa i fianchi completamente al suolo.", "Stretching", "Avanzato", "Femorali, Flessori anca, Adduttori", "Richiede mesi/anni di pratica progressiva. Non forzare mai. Usa blocchi se necessario."),
    ("Side split (Samakonasana)", "Gambe aperte lateralmente il più possibile, abbassa lentamente verso il pavimento.", "Stretching", "Avanzato", "Adduttori, Inguine, Catena posteriore mediale", "Ancora più difficile del front split. Progressione molto graduale necessaria."),
    ("Full wheel (Urdhva Dhanurasana)", "Da supino, mani a terra accanto alla testa, spingi in un arco completo con braccia e gambe.", "Stretching", "Avanzato", "Colonna vertebrale, Flessori anca, Pettorali, Spalle, Addominali", "Richiede grande mobilità. Ottima per contrastare la postura flessoria della vita moderna."),
    ("Camel pose (Ustrasana)", "In ginocchio, arretra le mani verso le caviglie aprendo il petto verso il soffitto.", "Stretching", "Avanzato", "Flessori anca, Addominali, Pettorali, Quadricipiti, Colonna", "Aprire progressivamente. Versione facilitata: mani ai fianchi. Non forzare il collo."),
    ("Pancake stretch statico", "Seduto con gambe aperte, inclinati in avanti tenendo il busto più orizzontale possibile.", "Stretching", "Avanzato", "Adduttori, Catena posteriore, Lombari", "Mantieni 3-5 minuti. Usa il respiro per rilassarti nella posizione. Non rimbalzare."),
    ("Scorpion stretch", "Sdraiato a pancia in giù, porta un piede verso la testa opposta ruotando il bacino.", "Stretching", "Avanzato", "Femorali, Flessori anca, Obliqui, Torace", "Versione avanzata. Porta il piede gradualmente. Mantieni le spalle a terra."),
    ("Standing forward fold completo", "In piedi, piegati in avanti cercando di appoggiare le mani piatte a terra, poi avanza.", "Stretching", "Avanzato", "Catena posteriore completa: femorali, lombari, polpacci, dorsali", "Testa rilassata. Piega leggermente le ginocchia se necessario all'inizio."),

    # ──────────────────────────────────────────────────────────────
    # FUNZIONALE - Principiante
    # ──────────────────────────────────────────────────────────────
    ("Farmer walk", "Tieni un peso in ogni mano (manubri, kettlebell) e cammina per 20-40 metri.", "Funzionale", "Principiante", "Trapezio, Core, Glutei, Polpacci, Presa", "Esercizio funzionale per eccellenza. Migliora postura, presa e stabilità del core."),
    ("Suitcase carry", "Come il farmer walk ma con peso su un solo lato. Opponi la tendenza a inclinarti.", "Funzionale", "Principiante", "Core anti-laterale, Obliqui, Quadrato dei lombi", "La resistenza unilaterale è la chiave: rafforza il core in modo asimmetrico come nella vita reale."),
    ("Pallof press", "Al cavo laterale, tieni l'impugnatura al petto e spingi in avanti resistendo alla rotazione.", "Funzionale", "Principiante", "Core, Obliqui, Trasverso addominale (anti-rotazione)", "Uno dei migliori esercizi anti-rotazione per il core. La resistenza vuole farti ruotare: tu resisti."),
    ("Dead bug con elastico", "Come il dead bug classico ma con un elastico attorno alle mani per aumentare la sfida.", "Funzionale", "Principiante", "Core, Trasverso, Coordinazione", "Aumenta l'attivazione del core rispetto al dead bug senza elastico."),
    ("Half-kneeling chop", "In posizione di affondo, porta il cavo o la fascia dall'alto verso il basso opposto.", "Funzionale", "Principiante", "Core, Obliqui, Spalle (anti-rotazione)", "Lavora il core in rotazione come nei movimenti sportivi. Mantieni il bacino stabile."),
    ("TRX row", "Corpo inclinato indietro con TRX, tira il corpo verso l'impugnatura.", "Funzionale", "Principiante", "Dorsali, Romboidi, Bicipiti, Core, Stabilizzatori scapola", "Varia l'angolo del corpo per aumentare o diminuire la difficoltà."),
    ("TRX squat", "Con TRX come supporto, esegui uno squat profondo con schiena verticale.", "Funzionale", "Principiante", "Quadricipiti, Glutei, Core, Caviglie", "Il TRX come contrappeso aiuta lo squat profondo con schiena verticale."),
    ("Band pull-apart", "Tieni una fascia elastica tesa davanti a te e allargala lateralmente fino al petto.", "Funzionale", "Principiante", "Romboidi, Trapezio medio, Deltoidi posteriori, Cuffia rotatori", "Essenziale per la salute delle spalle e per controbilanciare il lavoro di spinta."),
    ("Waiter carry", "Tieni un kettlebell o manubrio sopra la testa con il braccio teso e cammina.", "Funzionale", "Principiante", "Spalle, Core, Stabilizzatori scapola, Trapezio", "Il braccio deve rimanere verticale. Richiede grande stabilità della spalla."),
    ("Box step-up con peso", "Sale su una box tenendo manubri, poi scendi controllato.", "Funzionale", "Principiante", "Quadricipiti, Glutei, Core, Equilibrio", "Lavora la forza unilaterale. Il passo di discesa è quello più impegnativo."),
    ("Get-up semplificato", "Da sdraiato, alzati in piedi senza usare le mani, poi risdraiati.", "Funzionale", "Principiante", "Core, Flessori anca, Gambe, Coordinazione", "Semplificazione del Turkish get-up. Allena il pattern fondamentale del rialzarsi."),
    ("Cross-body carry", "Porta un peso in una mano all'altezza delle spalle e l'altro peso in basso sul lato opposto.", "Funzionale", "Principiante", "Core anti-rotazione e anti-laterale, Spalle", "Combinazione di waiter carry e suitcase carry. Sfida totale del core."),

    # ──────────────────────────────────────────────────────────────
    # FUNZIONALE - Intermedio
    # ──────────────────────────────────────────────────────────────
    ("Turkish get-up", "Da sdraiato con kettlebell sopra la testa, alzati in piedi mantenendo il peso alto.", "Funzionale", "Intermedio", "Core, Spalle, Glutei, Stabilizzatori totali, Flessori anca", "Considerato da molti l'esercizio completo per eccellenza. Impara la sequenza lentamente."),
    ("Kettlebell swing a due mani", "Hip hinge esplosivo proiettando il kettlebell verso l'alto con le braccia.", "Funzionale", "Intermedio", "Glutei, Femorali, Core, Lombari, Cardio", "Non è uno squat: è un hip hinge. I glutei propulsano, le braccia guidano. Ottimo metabolico."),
    ("Kettlebell goblet squat", "Tieni il kettlebell al petto, esegui uno squat profondo con ginocchia aperte.", "Funzionale", "Intermedio", "Quadricipiti, Glutei, Core, Flessori anca", "Il peso frontale aiuta a mantenere la schiena verticale. Eccellente per apprendere il pattern squat."),
    ("Kettlebell single arm press", "In piedi, premi il kettlebell con un braccio sopra la testa. Richiede stabilità del core.", "Funzionale", "Intermedio", "Deltoidi, Tricipiti, Core anti-laterale", "Il peso unilaterale richiede al core di resistere alla flessione laterale."),
    ("Renegade row", "In posizione push-up con manubri, esegui alternativamente una remata su ogni lato.", "Funzionale", "Intermedio", "Dorsali, Core, Pettorali, Stabilità rotazionale", "Non far ruotare il bacino durante la remata. Uno degli esercizi anti-rotazione più difficili."),
    ("Single-leg deadlift con manubrio", "Su una gamba sola, inclina il busto portando il manubrio verso il suolo.", "Funzionale", "Intermedio", "Femorali, Glutei, Core, Stabilizzatori caviglia", "Eccellente per trovare asimmetrie e migliorare l'equilibrio. Schiena neutra."),
    ("Rotational medicine ball throw", "Con palla medica, ruota il busto e lancia la palla contro un muro.", "Funzionale", "Intermedio", "Core, Obliqui, Spalle, Potenza rotatoria", "Ottimo per sport che richiedono rotazione (tennis, golf, baseball). Esplosivo."),
    ("Slam con pallone medico", "Solleva la palla medica sopra la testa e sbattila a terra con forza.", "Funzionale", "Intermedio", "Core, Dorsali, Spalle, Cardio metabolico", "Palla senza rimbalzo è più sicura. Ottimo sfogo di stress e condizionamento metabolico."),
    ("Walking lunge con twist", "Affondo camminate con una palla medica che ruoti al centro ad ogni passo.", "Funzionale", "Intermedio", "Quadricipiti, Core, Obliqui, Equilibrio", "Il twist aggiunge una componente di rotazione funzionale. Ottimo per gli sport."),
    ("Bear crawl", "In quadrupedia con ginocchia a pochi centimetri da terra, cammina avanti/indietro/lateralmente.", "Funzionale", "Intermedio", "Core, Spalle, Flessori anca, Quadricipiti, Coordinazione", "Esercizio di movimento funzionale. Mantieni la schiena piatta e il bacino basso."),
    ("Anti-rotation press", "Al cavo laterale, premi l'impugnatura in avanti e tienila tesa resistendo alla rotazione.", "Funzionale", "Intermedio", "Core anti-rotazione, Spalle, Trasverso", "Versione più impegnativa del Pallof press. Il braccio teso moltiplica il momento di forza."),

    # ──────────────────────────────────────────────────────────────
    # FUNZIONALE - Avanzato
    # ──────────────────────────────────────────────────────────────
    ("Barbell complex pesante", "Sequenza di 5-6 esercizi con il bilanciere senza mai appoggiarlo. Carico elevato.", "Funzionale", "Avanzato", "Corpo intero, Condizionamento metabolico avanzato", "Esempi: stacco+clean+front squat+press+back squat. Il carico non si posa mai."),
    ("Pistol squat con peso", "Squat su una gamba sola con un kettlebell o manubrio aggiuntivo.", "Funzionale", "Avanzato", "Quadricipiti, Glutei, Core, Equilibrio avanzato", "Prima padroneggia il pistol squat a corpo libero. Aggiungi peso gradualmente."),
    ("Single-arm kettlebell snatch", "Porta il kettlebell da terra direttamente sopra la testa in un unico movimento esplosivo.", "Funzionale", "Avanzato", "Corpo intero, Potenza, Coordinazione, Core", "Richiede tecnica e timing. Uno dei movimenti kettlebell più completi e sfidanti."),
    ("Double kettlebell clean & press", "Con due kettlebell, clean alle spalle e press sopra la testa simultaneamente.", "Funzionale", "Avanzato", "Corpo intero, Coordinazione bilaterale avanzata", "La doppia versione è molto più impegnativa per il core e la coordinazione."),
    ("Man maker", "Manubri a terra: push-up, row dx, row sx, jump feet in, squat, shoulder press.", "Funzionale", "Avanzato", "Corpo intero: pettorali, dorsali, gambe, spalle, core", "Uno degli esercizi più completi esistenti. Ogni ripetizione è una sequenza completa."),
    ("Heavy carry medley", "Porta diversi carichi (trapbar, manubri, kettlebell, sandbag) in sequenza senza riposo.", "Funzionale", "Avanzato", "Corpo intero, Resistenza alla fatica, Grip strength", "Simulazione di lavoro reale. Molto efficace per il condizionamento generale."),

    # ──────────────────────────────────────────────────────────────
    # POSTURA - Principiante
    # ──────────────────────────────────────────────────────────────
    ("Chin tuck", "Ritrai il mento verso il collo (doppio mento) senza muovere il busto. Tieni 5 secondi.", "Postura", "Principiante", "Flessori cervicali profondi, Longus colli", "Contrasta la postura con la testa in avanti tipica dell'uso dello smartphone. Fai 10-15 reps."),
    ("Wall angel", "Schiena al muro, braccia a 90° e poi scorri verso il soffitto mantenendo tutto a contatto.", "Postura", "Principiante", "Romboidi, Trapezio medio/inferiore, Deltoidi posteriori, Cuffia rotatori", "Se le braccia si staccano dal muro, lavora sulla mobilità delle spalle prima."),
    ("Chest opener con bastone", "Tieni un bastone o asciugamano con entrambe le mani dietro la schiena e apri il petto.", "Postura", "Principiante", "Pettorali, Deltoidi anteriori, Bicipiti", "Counterbalance per la postura cifotica. Apri le spalle indietro."),
    ("Scapular retraction", "Tira le scapole verso la colonna e verso il basso. Mantieni 5 secondi. Ripeti 15 volte.", "Postura", "Principiante", "Romboidi, Trapezio medio, Stabilizzatori scapola", "Fondamentale prima di qualsiasi esercizio per la schiena. Attiva i muscoli posturali."),
    ("Prone cobra", "Sdraiato a pancia in giù, solleva testa e petto con le braccia lungo i fianchi, palmi verso il suolo.", "Postura", "Principiante", "Estensori schiena, Romboidi, Cuffia rotatori", "Stimola i muscoli posturali della schiena. Tieni 5-10 secondi. 10-15 ripetizioni."),
    ("Supine thoracic extension", "Sdraiato su un foam roller posizionato trasversalmente a livello della zona toracica.", "Postura", "Principiante", "Colonna toracica, Pettorali, Intercostali", "Lascia che la gravità apra la colonna toracica. Sposta il rullo per coprire tutta la zona."),
    ("Hip flexor stretch posturale", "Affondo basso con ginocchio posteriore a terra e gluteo contratto, busto eretto.", "Postura", "Principiante", "Iliopsoas, Rettore femorale, Flessori anca", "I flessori anca corti inclinano il bacino anteriormente alterando la postura lombare."),
    ("Gluteal activation con fascia", "Con fascia attorno alle ginocchia, esegui mezzo squat lateralmente per attivare il gluteo medio.", "Postura", "Principiante", "Gluteo medio, Abduttori", "Il gluteo medio stabilizza il bacino in appoggio monopodalico. Fondamentale per la postura."),
    ("Deep neck flexor activation", "Sdraiato supino, esegui un chin tuck e poi solleva leggermente la testa (non il collo).", "Postura", "Principiante", "Flessori cervicali profondi, Longus colli/capitis", "Rinforzo specifico dei muscoli cervicali profondi. Fondamentale per la cervicalgia."),
    ("Serratus anterior activation", "In piedi vicino a un muro, spingi il palmo contro il muro tenendo il braccio teso.", "Postura", "Principiante", "Dentato anteriore, Stabilizzatori scapola", "Il dentato anteriore stabilizza la scapola. Il suo deficit causa la 'scapola alata'."),

    # ──────────────────────────────────────────────────────────────
    # POSTURA - Intermedio
    # ──────────────────────────────────────────────────────────────
    ("Face pull con cavo", "Al cavo alto, tira verso il viso allargando i gomiti come la posizione di ARROW.", "Postura", "Intermedio", "Deltoidi posteriori, Cuffia rotatori, Romboidi, Trapezio", "Se potessi fare un solo esercizio per la salute delle spalle, sarebbe questo. Sempre presente."),
    ("Band pull-apart W", "Tieni la fascia davanti a te e aprila portando le braccia a forma di W.", "Postura", "Intermedio", "Romboidi, Trapezio medio/inferiore, Deltoidi posteriori, Cuffia rotatori", "Variante più intensa del pull-apart standard. Schiaccia le scapole nella posizione W."),
    ("Wall slide", "Schiena al muro, porta i gomiti a 90° e scorrili verso il soffitto mantenendo contatto col muro.", "Postura", "Intermedio", "Trapezio inferiore, Serratus, Rotatori spalla, Romboidi", "Come i wall angel ma con enfasi diversa. Resistenza dell'attrito aiuta l'attivazione."),
    ("YWT raise prone", "Sdraiato a pancia in giù, forma con le braccia le lettere Y, W, T sollevandole dal suolo.", "Postura", "Intermedio", "Cuffia rotatori, Romboidi, Trapezio tutte le porzioni", "Ogni lettera colpisce una porzione diversa del trapezio. Usa pesi leggeri o solo corpo libero."),
    ("Side-lying clam", "Sdraiato su un fianco, ginocchia piegate, apri il ginocchio superiore come una vongola.", "Postura", "Intermedio", "Gluteo medio, Piriforme, Abduttori anca", "Fondamentale per la stabilità del bacino e la prevenzione degli infortuni al ginocchio."),
    ("Copenhagen plank", "Piede superiore su una panca, corpo laterale sollevato su avambraccio, tieni la posizione.", "Postura", "Intermedio", "Adduttori, Core, Obliqui", "Uno dei pochi esercizi che rinforza gli adduttori in modo isometrico. Previene le lesioni inguinali."),
    ("Reverse fly al cavo basso", "Al cavo basso, inclinati in avanti e porta le braccia di lato contraendo la parte posteriore.", "Postura", "Intermedio", "Deltoidi posteriori, Romboidi, Cuffia rotatori", "Ottimo sostituto del reverse fly con manubri. Mantiene la tensione lungo tutto il movimento."),
    ("Posterior pelvic tilt", "In piedi o sdraiato, appiattisci la zona lombare contro il pavimento/muro contraendo i glutei.", "Postura", "Intermedio", "Glutei, Addominali, Lombari", "Fondamentale per correggere la lordosi lombare eccessiva. Base di molti esercizi riabilitativi."),
    ("Thoracic extension su foam roller", "Posiziona il foam roller trasversalmente e stenditi indietro su di esso aprendo la colonna.", "Postura", "Intermedio", "Colonna toracica, Pettorali, Intercostali", "Sposta il rullo per mobilitare ogni segmento. Mantieni 30-60 secondi per posizione."),
    ("Half-kneeling Pallof press", "Pallof press eseguito in posizione di affondo su un ginocchio. Maggiore instabilità.", "Postura", "Intermedio", "Core anti-rotazione, Flessori anca, Glutei", "La posizione in ginocchio smascera le debolezze dell'anca e della colonna lombare."),

    # ──────────────────────────────────────────────────────────────
    # POSTURA - Avanzato
    # ──────────────────────────────────────────────────────────────
    ("Overhead squat", "Squat completo con bilanciere (o bastoni) sopra la testa, braccia verticali.", "Postura", "Avanzato", "Colonna, Spalle, Core, Mobilità totale", "Assessment e allenamento insieme. Rivela ogni limitazione di mobilità. Usato come test funzionale."),
    ("Turkish get-up pesante", "Turkish get-up con kettlebell pesante: ogni segmento va eseguito con precisione assoluta.", "Postura", "Avanzato", "Corpo intero, Stabilità complessa, Mobilità integrata", "Il peso non perdona gli errori tecnici. Costruisce la postura da terra verso l'alto."),
    ("Hanging from bar", "Appeso passivamente alla sbarra, lascia che la colonna si decomprima sotto il proprio peso.", "Postura", "Avanzato", "Colonna vertebrale (decompressione), Dorsali, Core", "2-3 minuti di decompressione. Ottimo dopo pesanti carichi assiali. Scioglie le tensioni."),
    ("Single-leg balance occhi chiusi", "In equilibrio su un piede solo, chiudi gli occhi e mantieni la posizione.", "Postura", "Avanzato", "Propriocezione, Core, Stabilizzatori caviglia e ginocchio", "La chiusura degli occhi rimuove il sistema visivo dall'equilibrio: sfida la propriocezione pura."),
    ("Snatch grip deadlift", "Stacco con presa molto larga (larghezza snatch). Richiede mobilità eccellente di tutto il corpo.", "Postura", "Avanzato", "Colonna, Dorsali, Glutei, Femorali, Mobilità totale", "L'ampia presa obbliga a una posizione di partenza ottimale. Eccellente per la postura sotto carico."),
]


def seed():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Controlla quanti esercizi ci sono già
    c.execute("SELECT COUNT(*) FROM esercizi_pt")
    existing = c.fetchone()[0]
    if existing > 0:
        print(f"[SKIP] Già presenti {existing} esercizi. Usa --force per sovrascrivere.")
        conn.close()
        return

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    inserted = 0
    for nome, descrizione, tipologia, livello, muscoli, note in ESERCIZI:
        c.execute(
            "INSERT INTO esercizi_pt (nome, descrizione, tipologia, livello, muscoli_coinvolti, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (nome, descrizione, tipologia, livello, muscoli, note, now)
        )
        inserted += 1

    conn.commit()
    conn.close()
    print(f"[OK] Inseriti {inserted} esercizi nel database.")

    # Riepilogo per categoria
    by_cat: dict[str, dict[str, int]] = {}
    for _, _, tip, liv, _, _ in ESERCIZI:
        by_cat.setdefault(tip, {})
        by_cat[tip][liv] = by_cat[tip].get(liv, 0) + 1
    print("\nRiepilogo per tipologia e livello:")
    for tip, livelli in sorted(by_cat.items()):
        totale = sum(livelli.values())
        print(f"  {tip:12} | Totale: {totale:3}  |  " +
              "  ".join(f"{l}: {n}" for l, n in sorted(livelli.items())))


if __name__ == "__main__":
    import sys
    if "--force" in sys.argv:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("DELETE FROM esercizi_pt")
        conn.commit()
        conn.close()
        print("[FORCE] Tabella svuotata.")
    seed()
