# MTUOC-TMX-selector

[Català](#català) | [English](#english) | [Español](#español)

---

## Català

**MTUOC-TMX-selector** és una aplicació d'escriptori amb interfície gràfica dissenyada per extreure submemòries de traducció (`.tmx`) manegables i d'alta qualitat a partir de fitxers TMX gegants (com els corpus massius d'OPUS, fins i tot comprimits en `.tmx.gz`) prenent com a referència els segments d'un fitxer de projecte **XLIFF** (`.xliff`, `.xlf`, `.sdlxliff`).

### Característiques principals
* **Lectura en *streaming* i tolerància a errors:** Processa fitxers TMX de diversos gigabytes (sense comprimir o en `.gz`) amb un consum mínim de memòria RAM i omet automàticament unitats XML mal formades sense interrompre el procés.
* **Similitud lèxica per paraules:** Calcula la distància d'edició a nivell de paraula (estil eines TAO) ignorant etiquetes HTML/XML, espais sobrants i diferències tipogràfiques.
* **Gestió intel·ligent de *placeables*:** Ignora xifres, codis alfanumèrics (`A1`, `b2.1`, `UTF-8`) i lletres aïllades durant la cerca de coincidències, i transfereix automàticament els valors reals del document XLIFF tant a l'origen com a la traducció de la submemòria resultant.
* **Validació neuronal de qualitat:**
  * **Detecció d'idioma (Lingua):** Verifica que tant el text de partida (SL) com el d'arribada (TL) pertanyin realment a les llengües esperades mitjançant un llindar de confiança absoluta o un marge de diferència respecte a la segona llengua més probable.
  * **Equivalència semàntica bilingüe (LaBSE):** Comprova mitjançant *embeddings* multilingües si la traducció del TMX correspon realment al segment original.
* **Registre detallat:** Genera un fitxer `*_verification.log` amb les puntuacions exactes de cada segment avaluat.

---

### 1. Descàrrega dels executables (Windows i macOS)

Si no vols instal·lar Python ni cap dependència, pots descarregar directament els executables preparats per a **Windows** i **macOS** a l'apartat **[Releases](../../releases)** d'aquest repositori:

* **Windows:** Descarrega el paquet `.zip` de Windows, descomprimeix-lo i executa `MTUOC-TMX-selector.exe`.
* **macOS:** Descarrega el paquet `.dmg` o `.zip` de macOS, mou `MTUOC-TMX-selector.app` a la carpeta *Aplicacions* i obre'l. *(La primera vegada, si macOS mostra un avís de seguretat, fes clic amb el botó dret sobre l'aplicació → **Obre**).*

> **Nota sobre la primera execució:** Si utilitzes la verificació semàntica amb **LaBSE** i el model no està inclòs localment dins del paquet, l'aplicació el descarregarà automàticament d'Internet la primera vegada que executis una extracció (uns 1,8 GB) i el desarà a la memòria cau del sistema per a usos posteriors.

---

### 2. Guia d'ús pas a pas

<img width="535" height="490" alt="image" src="https://github.com/user-attachments/assets/4af4d525-a410-4d19-a4fe-13d549bd7e1e" />


1. **Selecció de fitxers (*1. File Selection*):**
   * **Project XLIFF File:** Selecciona el fitxer `.xliff` del teu projecte de traducció.
   * **Input TMX / TMX.GZ File:** Selecciona el fitxer TMX gegant (pot ser `.tmx` o `.tmx.gz`). En carregar-lo, el programa escanejarà automàticament els primers segments per detectar els codis de llengua disponibles.
   * **Output Sub-memory TMX:** Indica on vols desar la submemòria resultant (per defecte s'omple automàticament al costat de l'XLIFF amb el sufix `_submemory.tmx`).
2. **Configuració de llengües (*2. Language Codes Configuration*):**
   * Tria als desplegables **Input Source Language (SL)** i **Input Target Language (TL)** els codis exactes que fa servir el TMX d'entrada (p. ex., `en` i `ca-ES`).
   * Els camps **Output SL Code** i **Output TL Code** s'omplen automàticament amb els mateixos valors, però són editables per si la teva eina TAO requereix codis específics (p. ex., `en-US`).
   * A sota dels desplegables veuràs en temps real a quina llengua del detector s'ha normalitzat cada codi.
3. **Paràmetres de filtratge (*3. Fuzzy Matching & Neural Quality Filters*):**
   * **Minimum Word Similarity (%):** Percentatge mínim de coincidència lèxica per paraules respecte als segments de l'XLIFF (recomanat: `70%` – `80%`).
   * **Filter misaligned SL/TL pairs:** Descarta parells del TMX on la longitud de l'original i la de la traducció tinguin una desproporció superior a `3:1`.
   * **Verify SL & TL languages (Lingua):** Comprova que els textos estiguin en l'idioma seleccionat. Un segment passa el filtre si la confiança absoluta supera **Min. Confidence (%)** *o bé* si la llengua esperada és la primera opció detectada amb un avantatge mínim de **OR Top-1 Margin (%)** sobre la segona.
   * **Verify translation equivalence (LaBSE):** Avalua la similitud semàntica entre l'original i la traducció (recomanat: `65%` – `75%`).
4. **Execució (*4. Extraction Progress*):**
   * Prem **Generate TMX Sub-memory**. Podràs seguir el progrés real en percentatge i revisar els resultats detallats tant a la finestra de registre com al fitxer `*_verification.log`.

---

### 3. Instal·lació i execució des del codi font (Python)

Si prefereixes executar el script `MTUOC-TMX-selector.py` directament amb Python (3.10 o superior), et recomanem crear un entorn virtual (`venv`):

```bash
git clone https://github.com/EL-TEU-USUARI/MTUOC-TMX-selector.git
cd MTUOC-TMX-selector
python3 -m venv venv
```

Activa l'entorn virtual:
* **Linux / macOS:** `source venv/bin/activate`
* **Windows:** `venv\Scripts\activate`

#### Opció A: Instal·lació per a ordinadors amb CPU (sense targeta gràfica NVIDIA)
Si treballes en un ordinador estàndard (Windows/Linux sense GPU dedicada o Mac), instal·la primer la versió lleugera de PyTorch per a CPU per estalviar més de 2 GB d'espai de descàrrega:

* **Windows / Linux (CPU):**
  ```bash
  pip install torch --index-url https://download.pytorch.org/whl/cpu
  pip install -r requirements.txt
  ```
* **macOS (Apple Silicon M1/M2/M3/M4 o Intel):**
  ```bash
  pip install -r requirements.txt
  ```
  *(A macOS, PyTorch utilitza automàticament l'acceleració **MPS** d'Apple Silicon si està disponible).*

#### Opció B: Instal·lació amb suport per a GPU (NVIDIA CUDA)
Si disposes d'una targeta gràfica **NVIDIA** a Windows o Linux i vols accelerar la verificació semàntica amb **LaBSE**, instal·la primer PyTorch amb suport CUDA (comprova la versió de CUDA del teu sistema, per exemple `cu121` o `cu124` al [web oficial de PyTorch](https://pytorch.org/get-started/locally/)):

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt
```

#### Execució del programa
```bash
python3 MTUOC-TMX-selector.py
```

---
---

## English

**MTUOC-TMX-selector** is a GUI desktop application designed to extract manageable, high-quality translation sub-memories (`.tmx`) from massive TMX files (such as large OPUS corpora, including `.tmx.gz` compressed files) using a project **XLIFF** file (`.xliff`, `.xlf`, `.sdlxliff`) as a reference.

### Key Features
* **Streaming Parser & Error Resilience:** Processes multi-gigabyte TMX files (plain or `.gz`) with minimal RAM usage, automatically sanitizing or skipping malformed XML translation units without aborting the run.
* **Word-Level Fuzzy Matching:** Computes edit distance at the word/token level (CAT-tool style) while stripping HTML/XML tags, redundant whitespace, and typographic variations.
* **Smart Placeable Handling:** Masks numbers, alphanumeric codes (`A1`, `b2.1`, `UTF-8`), and isolated single letters during fuzzy matching, then transfers the exact values from your XLIFF source into both the source and target segments of the output TMX.
* **Neural Quality Filters:**
  * **Language Identification (Lingua):** Verifies that both source (SL) and target (TL) segments match the expected languages using either an absolute confidence threshold or a top-1 margin over the second most likely language.
  * **Bilingual Semantic Verification (LaBSE):** Uses multilingual sentence embeddings to verify that the TMX target segment is an accurate translation of the source segment.
* **Detailed Audit Log:** Writes a `*_verification.log` file alongside the output TMX containing exact scores for every evaluated candidate.

---

### 1. Download Standalone Executables (Windows & macOS)

If you do not want to install Python or its dependencies, you can download ready-to-use executables for **Windows** and **macOS** from the **[Releases](../../releases)** section of this repository:

* **Windows:** Download the Windows `.zip` archive, extract it, and run `MTUOC-TMX-selector.exe`.
* **macOS:** Download the macOS `.dmg` or `.zip` archive, move `MTUOC-TMX-selector.app` to your *Applications* folder, and launch it. *(On first launch, if macOS displays a Gatekeeper warning, right-click the app → **Open**).*

> **First-run note:** When using **LaBSE** semantic verification (unless the model folder is bundled locally), the application will automatically download the model (~1.8 GB) on its first extraction run and cache it locally for future offline use.

---

### 2. Step-by-Step Usage Guide

<img width="535" height="490" alt="image" src="https://github.com/user-attachments/assets/4af4d525-a410-4d19-a4fe-13d549bd7e1e" />

1. **File Selection (*1. File Selection*):**
   * **Project XLIFF File:** Select your project's `.xliff` file.
   * **Input TMX / TMX.GZ File:** Select the large input TMX file (`.tmx` or `.tmx.gz`). The app will automatically scan the first entries to populate the available language codes.
   * **Output Sub-memory TMX:** Choose the destination path for the filtered TMX file (auto-filled next to your XLIFF file by default).
2. **Language Codes Configuration (*2. Language Codes Configuration*):**
   * Select the exact codes used in the input TMX from the **Input Source Language (SL)** and **Input Target Language (TL)** dropdowns (e.g., `en` and `ca-ES`).
   * **Output SL Code** and **Output TL Code** mirror the input codes automatically, but remain editable in case your CAT tool expects specific locale tags (e.g., `en-US`).
   * The status line below shows how each code maps to the language detector in real time.
3. **Matching & Quality Filters (*3. Fuzzy Matching & Neural Quality Filters*):**
   * **Minimum Word Similarity (%):** Minimum word-level similarity against your XLIFF segments (recommended: `70%` – `80%`).
   * **Filter misaligned SL/TL pairs:** Discards TMX entries where the character length ratio between source and target exceeds `3:1`.
   * **Verify SL & TL languages (Lingua):** Validates segment languages. A segment passes if its confidence is $\ge$ **Min. Confidence (%)** *or* if the expected language is the #1 prediction with at least **OR Top-1 Margin (%)** lead over the runner-up.
   * **Verify translation equivalence (LaBSE):** Checks semantic equivalence between SL and TL (recommended: `65%` – `75%`).
4. **Run Extraction (*4. Extraction Progress*):**
   * Click **Generate TMX Sub-memory**. You can monitor real-time progress and inspect detailed verification scores in both the UI log and the generated `*_verification.log` file.

---

### 3. Running from Source (Python)

To run `MTUOC-TMX-selector.py` directly with Python (3.10+), create and activate a virtual environment:

```bash
git clone https://github.com/YOUR-USERNAME/MTUOC-TMX-selector.git
cd MTUOC-TMX-selector
python3 -m venv venv
```

Activate the environment:
* **Linux / macOS:** `source venv/bin/activate`
* **Windows:** `venv\Scripts\activate`

#### Option A: CPU-Only Installation (No NVIDIA GPU)
If you are running on a standard CPU-only machine (Windows/Linux without an NVIDIA GPU, or Mac), install the CPU build of PyTorch first to save over 2 GB of disk space:

* **Windows / Linux (CPU):**
  ```bash
  pip install torch --index-url https://download.pytorch.org/whl/cpu
  pip install -r requirements.txt
  ```
* **macOS (Apple Silicon M1/M2/M3/M4 or Intel):**
  ```bash
  pip install -r requirements.txt
  ```
  *(On macOS, PyTorch automatically leverages Apple Silicon **MPS** hardware acceleration when available).*

#### Option B: GPU Installation (NVIDIA CUDA)
If you have an **NVIDIA** GPU on Windows or Linux and want faster **LaBSE** semantic inference, install PyTorch with CUDA support first (match your system's CUDA version, e.g., `cu121` or `cu124`, from the [official PyTorch instructions](https://pytorch.org/get-started/locally/)):

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt
```

#### Launch the Application
```bash
python3 MTUOC-TMX-selector.py
```

---
---

## Español

**MTUOC-TMX-selector** es una aplicación de escritorio con interfaz gráfica diseñada para extraer submemorias de traducción (`.tmx`) manejables y de alta calidad a partir de archivos TMX gigantes (como los corpus masivos de OPUS, incluso comprimidos en `.tmx.gz`) tomando como referencia los segmentos de un archivo de proyecto **XLIFF** (`.xliff`, `.xlf`, `.sdlxliff`).

### Características principales
* **Lectura en *streaming* y tolerancia a fallos:** Procesa archivos TMX de varios gigabytes (sin comprimir o en `.gz`) con un consumo mínimo de memoria RAM y omite automáticamente unidades XML mal formadas sin interrumpir el proceso.
* **Similitud léxica por palabras:** Calcula la distancia de edición a nivel de palabra (al estilo de las herramientas TAO) ignorando etiquetas HTML/XML, espacios sobrantes y diferencias tipográficas.
* **Gestión inteligente de *placeables*:** Ignora cifras, códigos alfanuméricos (`A1`, `b2.1`, `UTF-8`) y letras aisladas durante la búsqueda de coincidencias, y transfiere automáticamente los valores reales del documento XLIFF tanto al origen como a la traducción de la submemoria resultante.
* **Validación neuronal de calidad:**
  * **Detección de idioma (Lingua):** Verifica que tanto el texto de origen (SL) como el de destino (TL) pertenezcan realmente a los idiomas esperados mediante un umbral de confianza absoluta o un margen de diferencia respecto al segundo idioma más probable.
  * **Equivalencia semántica bilingüe (LaBSE):** Comprueba mediante *embeddings* multilingües si la traducción del TMX corresponde realmente al segmento original.
* **Registro detallado:** Genera un archivo `*_verification.log` con las puntuaciones exactas de cada segmento evaluado.

---

### 1. Descarga de los ejecutables (Windows y macOS)

Si no deseas instalar Python ni ninguna dependencia, puedes descargar directamente los ejecutables preparados para **Windows** y **macOS** en el apartado **[Releases](../../releases)** de este repositorio:

* **Windows:** Descarga el paquete `.zip` de Windows, descomprímelo y ejecuta `MTUOC-TMX-selector.exe`.
* **macOS:** Descarga el paquete `.dmg` o `.zip` de macOS, mueve `MTUOC-TMX-selector.app` a la carpeta *Aplicaciones* y ábrelo. *(La primera vez, si macOS muestra un aviso de seguridad, haz clic con el botón derecho sobre la aplicación → **Abrir**).*

> **Nota sobre la primera ejecución:** Si utilizas la verificación semántica con **LaBSE** y el modelo no está incluido localmente dentro del paquete, la aplicación lo descargará automáticamente de Internet la primera vez que ejecutes una extracción (aprox. 1,8 GB) y lo guardará en la caché del sistema para usos posteriores.

---

### 2. Guía de uso paso a paso

<img width="535" height="490" alt="image" src="https://github.com/user-attachments/assets/4af4d525-a410-4d19-a4fe-13d549bd7e1e" />

1. **Selección de archivos (*1. File Selection*):**
   * **Project XLIFF File:** Selecciona el archivo `.xliff` de tu proyecto de traducción.
   * **Input TMX / TMX.GZ File:** Selecciona el archivo TMX gigante (puede ser `.tmx` o `.tmx.gz`). Al cargarlo, el programa escaneará automáticamente los primeros segmentos para detectar los códigos de idioma disponibles.
   * **Output Sub-memory TMX:** Indica dónde quieres guardar la submemoria resultante (por defecto se rellena automáticamente junto al XLIFF con el sufijo `_submemory.tmx`).
2. **Configuración de idiomas (*2. Language Codes Configuration*):**
   * Elige en los desplegables **Input Source Language (SL)** e **Input Target Language (TL)** los códigos exactos que utiliza el TMX de entrada (p. ej., `en` y `es-ES`).
   * Los campos **Output SL Code** y **Output TL Code** se rellenan automáticamente con los mismos valores, pero son editables por si tu herramienta TAO requiere códigos específicos (p. ej., `en-US`).
   * Debajo de los desplegables verás en tiempo real a qué idioma del detector se ha normalizado cada código.
3. **Parámetros de filtrado (*3. Fuzzy Matching & Neural Quality Filters*):**
   * **Minimum Word Similarity (%):** Porcentaje mínimo de coincidencia léxica por palabras respecto a los segmentos del XLIFF (recomendado: `70%` – `80%`).
   * **Filter misaligned SL/TL pairs:** Descarta pares del TMX donde la longitud del original y la de la traducción tengan una desproporción superior a `3:1`.
   * **Verify SL & TL languages (Lingua):** Comprueba que los textos estén en el idioma seleccionado. Un segmento pasa el filtro si la confianza absoluta supera **Min. Confidence (%)** *o bien* si el idioma esperado es la primera opción detectada con una ventaja mínima de **OR Top-1 Margin (%)** sobre la segunda.
   * **Verify translation equivalence (LaBSE):** Evalúa la similitud semántica entre el original y la traducción (recomendado: `65%` – `75%`).
4. **Ejecución (*4. Extraction Progress*):**
   * Pulsa **Generate TMX Sub-memory**. Podrás seguir el progreso real en porcentaje y revisar los resultados detallados tanto en la ventana de registro como en el archivo `*_verification.log`.

---

### 3. Instalación y ejecución desde el código fuente (Python)

Si prefieres ejecutar el script `MTUOC-TMX-selector.py` directamente con Python (3.10 o superior), te recomendamos crear un entorno virtual (`venv`):

```bash
git clone https://github.com/TU-USUARIO/MTUOC-TMX-selector.git
cd MTUOC-TMX-selector
python3 -m venv venv
```

Activa el entorno virtual:
* **Linux / macOS:** `source venv/bin/activate`
* **Windows:** `venv\Scripts\activate`

#### Opción A: Instalación para ordenadores con CPU (sin tarjeta gráfica NVIDIA)
Si trabajas en un ordenador estándar (Windows/Linux sin GPU dedicada o Mac), instala primero la versión ligera de PyTorch para CPU para ahorrar más de 2 GB de descarga:

* **Windows / Linux (CPU):**
  ```bash
  pip install torch --index-url https://download.pytorch.org/whl/cpu
  pip install -r requirements.txt
  ```
* **macOS (Apple Silicon M1/M2/M3/M4 o Intel):**
  ```bash
  pip install -r requirements.txt
  ```
  *(En macOS, PyTorch utiliza automáticamente la aceleración **MPS** de Apple Silicon si está disponible).*

#### Opción B: Instalación con soporte para GPU (NVIDIA CUDA)
Si dispones de una tarjeta gráfica **NVIDIA** en Windows o Linux y quieres acelerar la verificación semántica con **LaBSE**, instala primero PyTorch con soporte CUDA (comprueba la versión de CUDA de tu sistema, por ejemplo `cu121` o `cu124`, en la [web oficial de PyTorch](https://pytorch.org/get-started/locally/)):

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt
```

#### Ejecución del programa
```bash
python3 MTUOC-TMX-selector.py
```
