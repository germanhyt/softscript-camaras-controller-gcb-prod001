import logging
import cv2
import re
from skimage.segmentation import clear_border
import numpy as np
from paddleocr import TextRecognition
import tensorrt as trt

# Obtener un logger específico para este módulo
tx_logger = logging.getLogger(__name__)

# --- INICIALIZACIÓN GLOBAL DE TextRecognition (solo reconocimiento) ---
try:
    recognizer = TextRecognition(
        model_name="PP-OCRv5_server_rec",
        device="cpu"  # usa "gpu:0" si migras a GPU posteriormente
    )
    tx_logger.info("TextRecognition inicializado globalmente en CPU.")
except Exception:
    tx_logger.exception("No se pudo inicializar TextRecognition.")
    recognizer = None


def preprocess_image(plate, binarization=False, clean_border=False,
                     filter_area=False, middle_part=False,
                     top_black=False, down_black=False):
    """
    Preprocesa la imagen para OCR:
      - convierte a LAB y aplica CLAHE
      - filtro bilateral
      - convierte a escala de grises
      - opcionalmente binariza, limpia bordes y filtra contornos
      - opcionalmente enmascara la parte media o tapa zonas superior/inferior
    """
    image_lab = cv2.cvtColor(plate, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(image_lab)

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(3, 3))
    cl = clahe.apply(l_channel)
    limg = cv2.merge((cl, a_channel, b_channel))

    filter_img = cv2.bilateralFilter(limg, 10, 75, 75)
    bgr_img = cv2.cvtColor(filter_img, cv2.COLOR_LAB2BGR)
    gray = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2GRAY)
    proc_img = gray

    if binarization:
        proc_img = cv2.adaptiveThreshold(
            proc_img, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            13, 8
        )
    if clean_border:
        proc_img = clear_border(proc_img)
    if filter_area:
        proc_img = filter_contours_by_area(proc_img)
    if middle_part:
        contornos, _ = cv2.findContours(
            proc_img.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        mask = np.zeros(proc_img.shape, dtype=np.uint8)
        mid_line = int(proc_img.shape[0] * 0.6)
        for cnt in contornos:
            x, y, w, h = cv2.boundingRect(cnt)
            if y <= mid_line <= (y + h):
                cv2.drawContours(mask, [cnt], -1, 255, -1)
        proc_img = cv2.bitwise_and(proc_img, mask)
    if top_black:
        top_rows = int(proc_img.shape[0] * 0.25)
        proc_img[:top_rows, :] = 0
    if down_black:
        bottom_rows = int(proc_img.shape[0] * 0.1)
        proc_img[-bottom_rows:, :] = 0

    return proc_img


def OCR(plate_img_preprocessed):
    """
    Realiza OCR con TextRecognition sobre la imagen preprocesada.
    Devuelve el texto o '??????' si falla.
    """
    global recognizer
    if recognizer is None:
        tx_logger.error("El reconocedor no está inicializado.")
        return "??????"

    # Asegurar 3 canales: TextRecognition espera HWC con 3 canales
    img = plate_img_preprocessed
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif img.shape[2] == 4:
        # en caso de canal alpha, descartar
        img = img[:, :, :3]

    try:
        # predict recibe una lista de imágenes para batch
        output = recognizer.predict(input=[img], batch_size=1)
    except Exception:
        tx_logger.exception("Error durante OCR con TextRecognition.")
        return "??????"

    if output:
        jr = output[0].json  # {'res':{'rec_text', 'rec_score', ...}}
        rec = jr.get("res", {})
        text = rec.get("rec_text", "??????")
    else:
        text = "??????"

    return text.strip() or "??????"


def filter_contours_by_area(image):
    """
    Filtra contornos de área inferior al promedio.
    """
    filtered = image.copy()
    contours, _ = cv2.findContours(
        filtered, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    areas = [cv2.contourArea(c) for c in contours]
    if not areas:
        return filtered
    avg_area = sum(areas) / len(areas)
    for c in contours:
        if cv2.contourArea(c) < avg_area:
            cv2.drawContours(filtered, [c], -1, 0, cv2.FILLED)
    return filtered


def dar_formato_placa(ocr_plate, tipo="peru"):
    """
    Formatea texto de placa al estándar peruano.
    """
    txt = ocr_plate.replace(" ", "").replace("-", "").upper()
    if tipo == "peru":
        if not txt.isalnum() or len(txt) < 6:
            return "??????"
        patrones = [
            r"^[A-Z]{1}[0-9]{1}[A-Z]{1}[0-9]{3}$",
            r"^[A-Z]{3}[0-9]{3}$",
            r"^[A-Z]{2}[0-9]{4}$",
            r"^[A-Z]{3}[0-9]{4}$"
        ]
        for pat in patrones:
            if re.fullmatch(pat, txt):
                return txt
        return "??????"
    tx_logger.warning(f"Tipo de placa no soportado: {tipo}")
    return "Tipo de placa no soportado."
