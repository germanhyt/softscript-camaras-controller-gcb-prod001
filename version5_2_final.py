import os
import cv2
import numpy as np
import time
import json
import random
import string
import tiktoken
import polars as pl
from polars.exceptions import NoDataError
from datetime import datetime
from google.cloud import bigquery
from google.auth.exceptions import DefaultCredentialsError
from google.api_core.exceptions import GoogleAPIError
import google.generativeai as genai
from google.generativeai import types as genai_types
from ultralytics import YOLO
import preprocesing as pr # Asumo que preprocesing.py está en el mismo directorio o accesible
import logging
import asyncio
import signal
import aiohttp
from api_integration import enviar_placa_segun_tipo


# ===================== CONFIGURACION DE LOGGING =====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
    handlers=[
        logging.FileHandler("app_monitor.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ===================== CONFIGURACION GLOBAL =====================
GCP_CREDENTIALS = os.environ.get("GCP_CREDENTIALS_PATH", "neat-chain-450900-a1-60b23b587aff.json")
API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyCNIgU3bTGM8hWop6a9BnYvFcmbJVVfiPg") # Reemplaza con tu API Key si no usas variables de entorno

CFG_TABLE_ID = "neat-chain-450900-a1.Estacionamiento.Configuracion de camaras"
VEH_TABLE_ID = "neat-chain-450900-a1.Estacionamiento.Vehiculos"
REG_TABLE_ID = "neat-chain-450900-a1.Estacionamiento.Registro"

TIME_EXP = 120.0  # Tiempo de expiracion para processed_cache en segundos
THROTTLE = 2.0  # Tiempo minimo en segundos entre llamadas al API/OCR para el mismo track_id
MIN_RATIO_PLATE = 0.9 # Ratio minimo de interseccion para deteccion de placas (local)
MIN_RATIO_AUTO = 0.3   # Ratio minimo de interseccion para deteccion de autos (Gemini)
CAMERA_RECONNECT_INTERVAL_SECONDS = 5
CSV_PATH = "plates.csv"

BQ_REG_BUFFER = []
BQ_VEH_BUFFER = []
BQ_BUFFER_MAX_SIZE = 50
BQ_BUFFER_FLUSH_INTERVAL_SECONDS = 30
LAST_REG_FLUSH_TIME = time.time()
LAST_VEH_FLUSH_TIME = time.time()
buffer_lock = asyncio.Lock()

bq = None
gem_model = None
model_plate = None
model_auto = None
df_plates = None

try:
    if not os.path.exists(GCP_CREDENTIALS):
        raise FileNotFoundError(f"Archivo credenciales GCP no encontrado: {GCP_CREDENTIALS}")
    bq = bigquery.Client.from_service_account_json(GCP_CREDENTIALS)
    logger.info("Cliente BigQuery inicializado.")

    if not API_KEY:
        raise ValueError("API_KEY de Gemini no configurada.")
    genai.configure(api_key=API_KEY)
    gem_model = genai.GenerativeModel(model_name="gemini-pro-vision")
    logger.info("Cliente Gemini API (google.generativeai) inicializado correctamente.")


    plate_engine = "placas.engine" # Asegurate que este archivo exista
    auto_engine = "yolo11n.pt"   # Asegurate que este archivo exista
    TRACKER_CFG = "bytetrack.yaml" # Asegurate que este archivo de configuracion de tracker exista

    if not os.path.exists(plate_engine): raise FileNotFoundError(f"Modelo YOLO placas no encontrado: {plate_engine}")
    if not os.path.exists(auto_engine): raise FileNotFoundError(f"Modelo YOLO autos no encontrado: {auto_engine}")

    model_plate = YOLO(plate_engine, task="detect")
    model_auto = YOLO(auto_engine, task="detect")
    logger.info("Modelos YOLO cargados.")

    if os.path.exists(CSV_PATH) and os.path.getsize(CSV_PATH) > 0:
        try:
            df_plates = pl.read_csv(CSV_PATH).with_columns([
                pl.col("placa").cast(pl.Utf8), pl.col("id_placa").cast(pl.Utf8),
            ])
        except NoDataError: # El archivo CSV esta vacio
            df_plates = pl.DataFrame({"placa": pl.Series([], dtype=pl.Utf8), "id_placa": pl.Series([], dtype=pl.Utf8)})
        except Exception as e: # Otros errores de lectura
            logger.error(f"Error al leer CSV {CSV_PATH} con Polars: {e}. Creando DataFrame vacio.")
            df_plates = pl.DataFrame({"placa": pl.Series([], dtype=pl.Utf8), "id_placa": pl.Series([], dtype=pl.Utf8)})
    else: # El archivo CSV no existe o esta vacio
        df_plates = pl.DataFrame({"placa": pl.Series([], dtype=pl.Utf8), "id_placa": pl.Series([], dtype=pl.Utf8)})
    
    try: # Intentar escribir/crear el CSV para asegurar que sea valido al inicio
        df_plates.write_csv(CSV_PATH)
    except Exception as e_csv_write:
        logger.error(f"No se pudo escribir/crear el archivo CSV inicial en {CSV_PATH}: {e_csv_write}")

    logger.info(f"CSV de placas ({CSV_PATH}) cargado/creado.")

except Exception as e:
    logger.critical(f"Error critico durante la inicializaciin sincrona: {e}", exc_info=True)
    exit(1) # Salir si hay un error critico en la inicializacion

# ===================== UTILIDADES =====================
def generar_id() -> str:
    chars = string.ascii_uppercase + string.digits
    return "".join(random.choices(chars, k=16))

def contar_tokens_texto(texto: str) -> int:
    try:
        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(texto))
    except Exception: # Podria fallar si el encoding no se encuentra o hay otro problema
        return 0 # Retornar 0 si no se pueden contar los tokens

async def analizar_con_gemini_async(roi_img: np.ndarray):
    global gem_model
    in_toks = 0
    out_text_for_log = "N/A" # Para loguear la respuesta cruda en caso de error JSON
    try:
        _, buf = cv2.imencode(".jpg", roi_img)
        img_bytes = buf.tobytes()
        prompt = """Eres un sistema experto cuya UNICA funcion es analizar imagenes de autos y responder en formato JSON valido.
Debes actuar siempre como un generador de JSONs y NO como un asistente conversacional.
Instrucciones estrictas:
1. Responde unicamente con un objeto JSON.
2. El objeto debe tener exactamente tres claves: "placa", "color", "marca".
3. Si no puedes determinar con total certeza alguno de los valores, escribe "??????" (seis signos de interrogacion).
4. No inventes datos. Si dudas, coloca "??????".
5. No anadas ningun texto adicional, explicacion, saludo ni comentarios fuera del JSON.
6. Los colores deben estar solo en ESPANOL.
7. El JSON debe estar en una sola linea, sin saltos de linea ni espacios innecesarios.
Formato obligatorio de la respuesta:
{"placa":"AKN-482","color":"Gris","marca":"Suzuki"}
Ejemplo de respuesta si algunos valores no se pueden determinar:
{"placa":"??????","color":"Negro","marca":"??????"}
Recuerda: SOLO debes devolver un JSON como respuesta. No realices ninguna otra accion."""
        
        image_part = genai_types.Part(inline_data=genai_types.Blob(mime_type="image/jpeg", data=img_bytes))
        in_toks = contar_tokens_texto(prompt) + int(len(img_bytes) / 1024 * 10) # Estimacion simple para imagen
        response = await gem_model.generate_content_async([prompt, image_part])
        out_text_for_log = response.text # Guardar texto para log antes de strip/parse
        out_text = response.text.strip()
        out_toks = contar_tokens_texto(out_text)
        info = json.loads(out_text)
        return info, in_toks, out_toks
    except json.JSONDecodeError as e:
        logger.warning(f"Error JSON en respuesta Gemini: {out_text_for_log}. Error: {e}")
        return {"placa": "??????", "color": "??????", "marca": "??????"}, in_toks, 0 # Retornar tokens de entrada
    except genai_types.generation_types.StopCandidateException as e: # Captura especifica para Gemini
        logger.error(f"Respuesta Gemini detenida: {e}. Candidates: {e.candidates if hasattr(e, 'candidates') else 'N/A'}")
        return {"placa": "??????", "color": "??????", "marca": "??????"}, in_toks, 0
    except GoogleAPIError as e: # Errores de la API de Google
        logger.error(f"Error API Google (Gemini): {e}")
        return {"placa": "??????", "color": "??????", "marca": "??????"}, 0, 0 # No hay tokens si la API falla
    except Exception as e:
        logger.error(f"Error inesperado en analizar_con_gemini_async: {e}", exc_info=True)
        return {"placa": "??????", "color": "??????", "marca": "??????"}, 0, 0 # Sin tokens

async def _insert_rows_to_bq_async(table_id: str, rows: list):
    if not rows: return
    try:
        logger.info(f"Insertando {len(rows)} filas en BQ {table_id}...")
        # La insercion se ejecuta en un thread separado para no bloquear el loop asyncio
        errors = await asyncio.to_thread(bq.insert_rows_json, table_id, list(rows)) # Enviar copia de la lista
        if errors:
            logger.error(f"Errores BQ ({table_id}): {errors}")
        else:
            logger.info(f"Lote de {len(rows)} filas insertado en {table_id}.")
    except Exception as e:
        logger.error(f"Excepcion en _insert_rows_to_bq_async para {table_id}: {e}", exc_info=True)

async def flush_buffer_async(buffer: list, table_id: str, last_flush_time_global_name: str, force_flush: bool = False):
    global LAST_REG_FLUSH_TIME, LAST_VEH_FLUSH_TIME # Necesario para modificar globales
    
    current_last_flush_time = globals()[last_flush_time_global_name]
    rows_to_send = []

    async with buffer_lock: # Asegurar acceso exclusivo al buffer y tiempo de flush
        should_flush = False
        if force_flush and buffer: # Forzar si hay elementos
            should_flush = True
        elif buffer and \
             (len(buffer) >= BQ_BUFFER_MAX_SIZE or \
              (time.time() - current_last_flush_time) >= BQ_BUFFER_FLUSH_INTERVAL_SECONDS):
            should_flush = True

        if should_flush:
            rows_to_send = list(buffer) # Copiar elementos a enviar
            buffer.clear() # Limpiar el buffer original
            globals()[last_flush_time_global_name] = time.time() # Actualizar tiempo de flush
    
    if rows_to_send: # Si hay filas para enviar (fuera del lock)
        await _insert_rows_to_bq_async(table_id, rows_to_send)

async def flush_reg_buffer_async_wrapper(force_flush: bool = False):
    await flush_buffer_async(BQ_REG_BUFFER, REG_TABLE_ID, "LAST_REG_FLUSH_TIME", force_flush)

async def flush_veh_buffer_async_wrapper(force_flush: bool = False):
    await flush_buffer_async(BQ_VEH_BUFFER, VEH_TABLE_ID, "LAST_VEH_FLUSH_TIME", force_flush)

def add_to_buffer(buffer: list, row: dict): # No necesita ser async si solo appendea
    buffer.append(row)

def lookup_or_create_vehiculo(placa: str) -> str:
    global df_plates # Necesario para modificar el DataFrame global
    try:
        # Buscar en el DataFrame de Polars
        df_res = df_plates.filter(pl.col("placa") == placa)
        if df_res.height > 0:
            return df_res.select("id_placa").item() # Devuelve el primer item de la columna

        # Si no existe, crear nuevo ID y anadirlo
        new_id = generar_id()
        df_new_row = pl.DataFrame([{"placa": placa, "id_placa": new_id}])
        df_plates = pl.concat([df_plates, df_new_row], how="vertical",) # In-memory

        # Guardar el DataFrame actualizado en el CSV
        try:
            df_plates.write_csv(CSV_PATH) # Sobrescribe el archivo
        except Exception as e_csv:
            logger.error(f"Error al escribir en {CSV_PATH}: {e_csv}")
        
        # Anadir al buffer para BQ
        add_to_buffer(BQ_VEH_BUFFER, {"placa": placa, "id_placa": new_id})
        return new_id
    except Exception as e: # Captura errores mas generales
        logger.error(f"Error inesperado en lookup_or_create_vehiculo para '{placa}': {e}", exc_info=True)
        return generar_id() # Retornar un ID generado para evitar fallos mayores

def anadir_registro_a_buffer(cfg, idp, placa, color, marca, tokens):
    now = datetime.now()
    row = {
        "fecha": now.date().isoformat(), # Formato YYYY-MM-DD
        "hora": now.time().strftime("%H:%M:%S"), # Formato HH:MM:SS
        "tipo_camara": cfg["tipo_camara"],
        "codigo_lugar": cfg["codigo_lugar"],
        "stream_url": cfg["stream_url"],
        "id_placa": idp,
        "placa": placa,
        "color": color,
        "marca": marca,
        "tokens": str(tokens) # BQ prefiere strings para campos numericos flexibles
    }
    add_to_buffer(BQ_REG_BUFFER, row)

# ===================== CLASE CAMARA =====================
class Camara:
    def __init__(self, cfg):
        self.cfg = cfg
        self.stream_url = cfg["stream_url"]
        self.cap = None
        self.is_connected = False
        self.last_reconnect_attempt = 0
        self.roi_poly = None
        try:
            # Asegurarse que las coordenadas ROI son numeros
            self.roi_poly = np.array([
                [float(cfg["p1_x"]), float(cfg["p1_y"])],
                [float(cfg["p2_x"]), float(cfg["p2_y"])],
                [float(cfg["p3_x"]), float(cfg["p3_y"])],
                [float(cfg["p4_x"]), float(cfg["p4_y"])],
            ], dtype=np.float32)
        except KeyError as e: # Si falta alguna coordenada en la config
            logger.error(f"Falta config ROI camara {cfg.get('codigo_lugar', 'N/A')}: {e}")
        except ValueError as e: # Si alguna coordenada no es un numero valido
             logger.error(f"Valor invalido ROI camara {cfg.get('codigo_lugar', 'N/A')}: {e}")


        self.model = model_auto if cfg["gemini"] else model_plate
        self.track_cache = {}  # Cache para track_id -> (idp, placa, color, marca, tokens)
        self.processed_cache = {}  # Cache para idp -> timestamp (para evitar registros duplicados recientes)
        self.last_call = {} # Cache para track_id -> timestamp (para throttling)
        self._connect_sync() # Intentar conectar sincronicamente al inicio

    def _connect_sync(self): # Conexion inicial sincrona
        logger.info(f"Conectando (sync) camara: {self.cfg.get('codigo_lugar', self.stream_url)}")
        if self.cap: self.cap.release() # Liberar si ya existe
        try:
            self.cap = cv2.VideoCapture(self.stream_url)
            if self.cap and self.cap.isOpened():
                self.is_connected = True
                logger.info(f"Camara {self.cfg.get('codigo_lugar', 'N/A')} conectada (sync).")
            else:
                self.is_connected = False
                logger.warning(f"Fallo conectar (sync) camara {self.cfg.get('codigo_lugar', 'N/A')}.")
        except Exception as e:
            self.is_connected = False; logger.error(f"Excepcion conectar (sync): {e}", exc_info=True)
        self.last_reconnect_attempt = time.time()

    async def try_reconnect_async(self): # Intento de reconexion asincrono
        logger.info(f"Reconectando (async) camara: {self.cfg.get('codigo_lugar', self.stream_url)}")
        if self.cap: await asyncio.to_thread(self.cap.release)
        try:
            new_cap = await asyncio.to_thread(cv2.VideoCapture, self.stream_url)
            is_opened = await asyncio.to_thread(new_cap.isOpened) if new_cap else False # Verificar si se abrio
            if is_opened:
                self.cap = new_cap; self.is_connected = True
                logger.info(f"Camara {self.cfg.get('codigo_lugar', 'N/A')} reconectada (async).")
            else: # Si no se pudo abrir
                if new_cap: await asyncio.to_thread(new_cap.release) # Liberar el objeto si se creo
                self.is_connected = False
                logger.warning(f"Fallo reconectar (async) camara {self.cfg.get('codigo_lugar', 'N/A')}.")
        except Exception as e:
            self.is_connected = False; logger.error(f"Excepcion reconectar (async): {e}", exc_info=True)
        self.last_reconnect_attempt = time.time()

    async def procesar_frame_async(self, frame_param):
        if self.roi_poly is None: return # No procesar si el ROI no esta definido
        current_frame = frame_param # Usar el frame pasado como argumento
        try:
            now = time.time()
            # Limpiar cache de placas procesadas (para evitar duplicados en BQ)
            for idp, ts in list(self.processed_cache.items()): # Iterar sobre copia para permitir eliminacion
                if now - ts > TIME_EXP: del self.processed_cache[idp]

            clases = [2, 7] if self.cfg["gemini"] else [0] # auto, camioneta para gemini; placa para local
            conf = 0.5 if self.cfg["gemini"] else 0.7 # Confianza minima
            
            det = None
            try: # Ejecutar YOLO en un thread para no bloquear el loop
                def yolo_track_sync(current_frame_for_yolo): # Funcion wrapper para yolo
                    gen = self.model.track(current_frame_for_yolo, persist=True, stream=True, tracker=TRACKER_CFG, classes=clases, conf=conf, verbose=False)
                    return next(gen, None) # Obtener el primer resultado del generador
                det = await asyncio.to_thread(yolo_track_sync, current_frame)
            except Exception as e_yolo:
                logger.error(f"Error YOLO camara {self.cfg['codigo_lugar']}: {e_yolo}", exc_info=True)
                return # Salir si YOLO falla

            if not det or not hasattr(det, 'boxes') or len(det.boxes) == 0: return # No hay detecciones

            for i in range(len(det.boxes)): # Iterar sobre las detecciones
                box = det.boxes[i]
                if box.id is None: continue # Necesitamos track_id

                x1, y1, x2, y2 = box.xyxy.cpu().numpy().astype(int)[0]
                track_id = int(box.id.cpu().numpy()[0])

                # --- MODIFICACION IMPORTANTE ---
                # Si el track_id ya esta en el cache Y LA PLACA ES VALIDA (implicito por la nueva logica de abajo), saltar.
                # Si la placa fue '??????', no estara en el cache, asi que se reintentara.
                if track_id in self.track_cache:
                    # Si ya esta en el cache, significa que ya se proceso exitosamente.
                    # Podemos anadir una logica aqui para actualizar datos si fuera necesario,
                    # pero por ahora, si esta, es que ya se proceso bien.
                    continue

                # ROI check y Throttling
                rect = np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=np.float32)
                inter_area = 0.0
                try:
                    if self.roi_poly.shape[0] >=3 and rect.shape[0] == 4: # Ambas deben ser poligonos validos
                        inter_area, _ = cv2.intersectConvexConvex(self.roi_poly, rect)
                        inter_area = float(inter_area) if isinstance(inter_area, (np.ndarray, float, int)) else 0.0
                except Exception as e_intersect: # cv2.intersectConvexConvex puede fallar
                    logger.warning(f"Error intersectConvexConvex track_id {track_id}: {e_intersect}. Inter Area = 0.")
                
                bbox_area = max(1.0, float((x2 - x1) * (y2 - y1))) # Evitar division por cero
                ratio_threshold = MIN_RATIO_AUTO if self.cfg["gemini"] else MIN_RATIO_PLATE
                if inter_area < ratio_threshold * bbox_area or (now - self.last_call.get(track_id, 0)) < THROTTLE:
                    continue # Saltar si no cumple ROI o por throttling
                
                self.last_call[track_id] = now # Actualizar tiempo de ultimo procesamiento para este track_id
                crop = current_frame[y1:y2, x1:x2]
                placa, color, marca, tokens_gen = "??????" , "??????" , "??????", 0

                if self.cfg["gemini"]:
                    try:
                        info, in_t, out_t = await analizar_con_gemini_async(crop)
                        placa_raw, color, marca = info.get("placa","??????"), info.get("color","??????"), info.get("marca","??????")
                        tokens_gen = in_t + out_t
                        # Formatear placa solo si no es la cadena de error por defecto
                        placa = await asyncio.to_thread(pr.dar_formato_placa, placa_raw, "peru") if placa_raw != "??????" else "??????";
                    except Exception as e_gemini: # Captura errores durante el analisis con Gemini
                        logger.error(f"Error analizar_con_gemini_async track_id {track_id}: {e_gemini}", exc_info=True)
                else: # OCR Local
                    try:
                        proc_img = await asyncio.to_thread(pr.preprocess_image, crop, False, False, False, False, True, True)
                        ocr_text = await asyncio.to_thread(pr.OCR, proc_img)
                        placa = await asyncio.to_thread(pr.dar_formato_placa, ocr_text, "peru") if ocr_text else "??????";
                    except Exception as e_ocr: # Captura errores durante el OCR local
                        logger.error(f"Error OCR local (async) track_id {track_id}: {e_ocr}", exc_info=True)
                
                # --- INICIO DE LA CORRECCION PRINCIPAL ---
                if placa == "??????" or not placa: # Si la placa es invalida o vacia
                    # No anadir al track_cache, para que se pueda reintentar en el futuro.
                    # Simplemente continuar con la siguiente deteccion.
                    continue
                # --- FIN DE LA CORRECCION PRINCIPAL ---

                # Si la placa es VALIDA, entonces proceder a almacenarla en track_cache y procesarla
                idp = lookup_or_create_vehiculo(placa) # Obtener/crear ID de vehiculo
                self.track_cache[track_id] = (idp, placa, color, marca, tokens_gen) # Cachear el resultado exitoso

                # Si este idp (placa unica) no ha sido procesado recientemente (para evitar duplicados en BQ)
                if idp not in self.processed_cache:
                    anadir_registro_a_buffer(self.cfg, idp, placa, color, marca, tokens_gen)
                    # Enviar placa a la API del estacionamiento
                    try:
                        # TEMPORAL: Valores fijos hasta agregar columnas en BigQuery
                        # TODO: Agregar id_sede e id_puerta a BigQuery y cambiar esto
                        id_sede = 1  # Cambiar según tu configuración
                        id_puerta = 1  # Cambiar según tu configuración
                        tipo_camara = self.cfg.get("tipo_camara", "entrada")
                        asyncio.create_task(enviar_placa_segun_tipo(placa, id_sede, id_puerta, tipo_camara))
                    except Exception as e_api:
                        logger.warning(f"No se pudo enviar placa {placa} a la API: {e_api}")
                    self.processed_cache[idp] = now # Marcar como procesado recientemente
        except Exception as e: # Error general en el procesamiento del frame
            logger.error(f"Error general procesar_frame_async camara {self.cfg['codigo_lugar']}: {e}", exc_info=True)

    async def release_async(self): # Liberar recursos de la camara
        if self.cap:
            logger.info(f"Liberando camara (async) {self.cfg.get('codigo_lugar', self.stream_url)}")
            await asyncio.to_thread(self.cap.release)
            self.cap = None
        self.is_connected = False

# ===================== TAREA PERIODICA DE FLUSH DE BUFFERS =====================
async def periodic_buffer_flush_task():
    while True:
        await asyncio.sleep(BQ_BUFFER_FLUSH_INTERVAL_SECONDS / 2) # Intervalo mas corto para chequeos frecuentes
        await flush_reg_buffer_async_wrapper()
        await flush_veh_buffer_async_wrapper()

# ===================== CONFIGURACION MULTICAMARA =====================
cams = []
try:
    query = f"SELECT codigo_lugar, tipo_camara, stream_url, p1_x, p1_y, p2_x, p2_y, p3_x, p3_y, p4_x, p4_y, gemini FROM `{CFG_TABLE_ID}`"
    logger.info(f"Consultando config camaras desde: {CFG_TABLE_ID}")
    rows = bq.query(query).result() # Bloqueante, pero es en la inicializacion
    
    def to_bool(val): # Funcion para convertir valores a booleano de forma flexible
        if isinstance(val, bool): return val
        if isinstance(val, (int, float)): return val != 0 # 0 es False, cualquier otro numero es True
        if isinstance(val, str): return val.lower() in ['true', '1', 't', 'y', 'yes']
        return False # Por defecto, si no se reconoce, es False

    cams_config = [dict(row.items()) for row in rows]
    for cfg_dict in cams_config:
        cfg_dict["gemini"] = to_bool(cfg_dict.get("gemini")) # Convertir 'gemini' a booleano
        # Validar coordenadas ROI
        roi_coords_valid = True
        required_roi_keys = [f'p{i}_{axis}' for i in range(1,5) for axis in ['x','y']]
        for key in required_roi_keys:
            if key not in cfg_dict or not isinstance(cfg_dict[key], (int, float)):
                logger.error(f"Coordenada ROI '{key}' faltante/invalida camara {cfg_dict.get('codigo_lugar', 'N/A')}. Debe ser numero.")
                roi_coords_valid = False; break
        if roi_coords_valid: cams.append(Camara(cfg_dict))
        else: logger.warning(f"ROI incompleto o con valores invalidos para URL {cfg_dict.get('stream_url', 'N/A')}. Camara no procesada.")
    if not cams: logger.warning("No se configuraron camaras validas.")
except Exception as e_cfg_load:
    logger.critical(f"Error cargando config camaras: {e_cfg_load}", exc_info=True)

# ===================== BUCLE PRINCIPAL ASINCRONO =====================
async def main_async():
    logger.info("Iniciando bucle principal ASINCRONO (headless).")
    flush_task = asyncio.create_task(periodic_buffer_flush_task()) # Tarea para flush periodico de buffers BQ
    running = True # Flag para controlar el bucle principal

    # Manejadores de senales para cierre ordenado
    def signal_handler_interrupt():
        nonlocal running
        logger.info("Senal SIGINT (Ctrl+C) recibida, iniciando apagado...")
        running = False
    
    def signal_handler_term(): # Para senales de terminacion (ej. systemd, docker)
        nonlocal running
        logger.info("Senal SIGTERM recibida, iniciando apagado...")
        running = False

    loop = asyncio.get_event_loop()
    try: # add_signal_handler puede no estar disponible en todos los S.O. (ej. Windows con ProactorEventLoop)
        loop.add_signal_handler(signal.SIGINT, signal_handler_interrupt)
        loop.add_signal_handler(signal.SIGTERM, signal_handler_term)
    except NotImplementedError: # Comun en Windows
        logger.warning("add_signal_handler no disponible en este sistema (Windows). Usa Ctrl+Break o cierra la ventana.")
    except AttributeError: # Para versiones antiguas de Python o sistemas sin esta funcionalidad
        logger.warning("loop.add_signal_handler no es un atributo (puede ser una version antigua de Python o un sistema no compatible).")


    try:
        while running: # Bucle principal del programa
            if not cams: # Si no hay camaras configuradas
                logger.info("No hay camaras para procesar. Esperando...")
                await asyncio.sleep(5); continue # Esperar y reintentar

            active_processing_tasks = []
            for cam in cams: # Iterar sobre las camaras configuradas
                try:
                    if not cam.is_connected: # Si la camara no esta conectada
                        if time.time() - cam.last_reconnect_attempt > CAMERA_RECONNECT_INTERVAL_SECONDS:
                            await cam.try_reconnect_async() # Intentar reconectar
                        if not cam.is_connected: continue # Si sigue sin conectar, pasar a la siguiente
                    
                    if cam.is_connected and cam.cap: # Si esta conectada y tiene captura
                        ret, frame_data = await asyncio.to_thread(cam.cap.read) # Leer frame en thread
                        if ret and frame_data is not None: # Si se leyo el frame correctamente
                            # Crear una tarea para procesar el frame (copia para evitar corrupcion)
                            active_processing_tasks.append(asyncio.create_task(cam.procesar_frame_async(frame_data.copy())))
                        elif not ret: # Si fallo la lectura del frame
                            logger.warning(f"Fallo leer frame camara {cam.cfg['codigo_lugar']}. Marcando reconexion.")
                            cam.is_connected = False; cam.last_reconnect_attempt = time.time() # Marcar para reconexion
                            if cam.cap: await cam.release_async() # Liberar captura actual
                except Exception as e_cam_loop: # Error en el bucle de una camara especifica
                    logger.error(f"Error bucle externo camara {cam.cfg.get('codigo_lugar', 'N/A')}: {e_cam_loop}", exc_info=True)
                    if 'cam' in locals() and isinstance(cam, Camara): # Asegurar que cam existe y es una instancia de Camara
                         cam.is_connected = False; cam.last_reconnect_attempt = time.time() # Marcar para reconexion
            
            if active_processing_tasks: # Si hay tareas de procesamiento activas
                results = await asyncio.gather(*active_processing_tasks, return_exceptions=True) # Esperar a que todas terminen
                for i, result in enumerate(results): # Revisar resultados por si hubo excepciones
                    if isinstance(result, Exception):
                        logger.error(f"Excepcion en una tarea de procesamiento de frame (indice {i}): {result}", exc_info=result)
            
            await asyncio.sleep(0.01) # Pequena pausa para ceder control y no consumir 100% CPU

    except KeyboardInterrupt: # Si se presiona Ctrl+C directamente (no manejado por signal_handler)
        logger.info("KeyboardInterrupt (Ctrl+C) directa. Apagando...")
    except Exception as e_main_loop: # Error critico en el bucle principal
        logger.critical(f"Error critico bucle principal async: {e_main_loop}", exc_info=True)
    finally: # Limpieza al finalizar
        logger.info("Limpiando recursos (async)...")
        running = False # Asegurar que el bucle termine si aun no lo ha hecho
        if flush_task and not flush_task.done(): # Cancelar la tarea de flush si sigue activa
            flush_task.cancel()
            try: await flush_task # Esperar a que la cancelacion se complete
            except asyncio.CancelledError: logger.info("Tarea flush periodico cancelada.")
            except Exception as e_flush_task: logger.error(f"Error al esperar la tarea de flush: {e_flush_task}")
        
        logger.info("Realizando flush final buffers BQ...")
        await flush_reg_buffer_async_wrapper(force_flush=True) # Forzar flush de registros
        await flush_veh_buffer_async_wrapper(force_flush=True) # Forzar flush de vehiculos

        await asyncio.sleep(1) # Dar un pequeno tiempo para que las inserciones BQ se completen

        for cam in cams: # Liberar todas las camaras
            try: await cam.release_async()
            except Exception as e_release: logger.error(f"Error liberando camara: {e_release}")
        logger.info("Programa finalizado.")

if __name__ == "__main__":
    try:
        asyncio.run(main_async())
    except RuntimeError as e: # Manejo de error comun al ejecutar asyncio.run() en algunos entornos
        if "asyncio.run() cannot be called from a running event loop" in str(e):
            logger.warning("asyncio.run() no se puede llamar desde un bucle de eventos en ejecucion.")
        else:
            raise # Re-lanzar si es otro RuntimeError