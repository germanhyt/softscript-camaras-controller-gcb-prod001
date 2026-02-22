"""
Función para integrar con la API del estacionamiento
"""
import logging
import aiohttp
import asyncio

logger = logging.getLogger(__name__)

async def enviar_placa_a_api(placa: str, id_sede: int, id_puerta: int):
    """
    Envia los datos de la placa detectada a la API del estacionamiento.
    
    Args:
        placa: Numero de placa detectado (formato: XXX### o XXX-###)
        id_sede: ID de la sede (obtenido de la configuracion de camara)
        id_puerta: ID de la puerta (obtenido de la configuracion de camara)
    
    Returns:
        tuple: (exito: bool, respuesta: dict o str)
    """
    url = "https://admin.estacionamiento.gcbprojects.site/api/v1/placa-camara/recibir"
    
    # Token de autorización
    token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJhdWQiOiIwMTliMjNiYS02ZTVjLTcyM2UtYTVmYi05MDEzMGRhMmFlY2UiLCJqdGkiOiJlMjQ3MzU3MjRhM2M3ZTQyODg2OWMyMzhlMzhkZjM1MzZkYzU1MzBkNDRiZDRmMTQyMDYwMTljMjZkMDc4N2ZmYjdkMTIzNzdhMzNjMTE5ZiIsImlhdCI6MTc3MDMyNjczNy45NTM0OTYsIm5iZiI6MTc3MDMyNjczNy45NTM1MTYsImV4cCI6MTgwMTg2MjczNy45MzQ3MDQsInN1YiI6IjE1Iiwic2NvcGVzIjpbXX0.0V7ZcdwcY1MsTwtcDv4LHNnFjR__7yFPA4S9vRtGboOCse9TSar9Uyf3-ygdDBBAvaZ7iu2wp1b3Yo2e2UQhQn02RGr0AGfgEfwtYLTDNOemZWjS-FMw5ENqhMATbaFxbs2sx4Oy2OpmJ6bwE1Z21q3bTVvVfZBf6jsJ6B3silJw8dQKz6ndRtWoioLfUPTmY_TQ9Pl2BT8IKchJXTEuGu3fPAdDAsS4JuPqbt9aSUhg76BnwuWSUgiss-D6c5lN42pJtUFCD1EJPQewJp1lbDgvl058pA3mnWmzcXOFjU1POr07xBMnepkmA3lOUlqxk3a8aEYs_O75_9FoPaGxJjBLK0uqKFBd9YbFPShCSysPaqmMPLkC2d96wzIbuAOp5KtpvZHDd9o6hsDobAP0ovhmtu7zQmmeCzwwsy27QHFM5_ntR4pcA5HpsZvbLCjWuePbkyyDRKMC6_W-g2whO1Twbp4kit1GWOqfhjqSGYc_UmKClZyMB2LYcOiuG_bPdwjvRylv_WsQSSUXjy_jzX9zLFTPgv5FnaQXgicbrNXYu6-oGpeeSIuL01rqw9y8skgEz8y2XnVaCH6RKETy0oc-GbcuCaRk_bDPKH_aVPqeiEdnwgyENx1T8UigTNjWDdnx8ztUM3G8JSC_enUI7DuW9j04i8pgcO-afg2i0I8"
    
    # Headers con autorización
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    # Formatear placa con guión si no lo tiene
    placa_formateada = placa
    if "-" not in placa and len(placa) == 6:
        placa_formateada = f"{placa[:3]}-{placa[3:]}"
    
    payload = {
        "placa": placa_formateada,
        "id_sede": int(id_sede),
        "id_puerta": int(id_puerta)
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    try:
                        response_data = await response.json()
                        logger.info(f"✓ API respuesta exitosa para placa {placa_formateada} (sede:{id_sede}, puerta:{id_puerta}): {response_data}")
                        return True, response_data
                    except Exception:
                        response_text = await response.text()
                        logger.info(f"✓ API respuesta exitosa para placa {placa_formateada}: {response_text}")
                        return True, response_text
                else:
                    error_text = await response.text()
                    logger.warning(f"⚠ API respondió con status {response.status} para placa {placa_formateada}: {error_text}")
                    return False, error_text
    except asyncio.TimeoutError:
        logger.error(f"✗ Timeout al enviar placa {placa_formateada} a la API")
        return False, "Timeout"
    except aiohttp.ClientError as e:
        logger.error(f"✗ Error de cliente HTTP al enviar placa {placa_formateada}: {e}")
        return False, str(e)
    except Exception as e:
        logger.error(f"✗ Error inesperado al enviar placa {placa_formateada} a la API: {e}", exc_info=True)
        return False, str(e)


async def marcar_salida_api(placa: str, id_sede: int, id_puerta: int):
    """
    Marca salida de la placa detectada en el endpoint de salida.

    Args:
        placa: Numero de placa detectado (formato: XXX### o XXX-###)
        id_sede: ID de la sede
        id_puerta: ID de la puerta

    Returns:
        tuple: (exito: bool, respuesta: dict o str)
    """
    url = "https://admin.estacionamiento.gcbprojects.site/v1/placa-camara/marcar-salida"

    token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJhdWQiOiIwMTliMjNiYS02ZTVjLTcyM2UtYTVmYi05MDEzMGRhMmFlY2UiLCJqdGkiOiJlMjQ3MzU3MjRhM2M3ZTQyODg2OWMyMzhlMzhkZjM1MzZkYzU1MzBkNDRiZDRmMTQyMDYwMTljMjZkMDc4N2ZmYjdkMTIzNzdhMzNjMTE5ZiIsImlhdCI6MTc3MDMyNjczNy45NTM0OTYsIm5iZiI6MTc3MDMyNjczNy45NTM1MTYsImV4cCI6MTgwMTg2MjczNy45MzQ3MDQsInN1YiI6IjE1Iiwic2NvcGVzIjpbXX0.0V7ZcdwcY1MsTwtcDv4LHNnFjR__7yFPA4S9vRtGboOCse9TSar9Uyf3-ygdDBBAvaZ7iu2wp1b3Yo2e2UQhQn02RGr0AGfgEfwtYLTDNOemZWjS-FMw5ENqhMATbaFxbs2sx4Oy2OpmJ6bwE1Z21q3bTVvVfZBf6jsJ6B3silJw8dQKz6ndRtWoioLfUPTmY_TQ9Pl2BT8IKchJXTEuGu3fPAdDAsS4JuPqbt9aSUhg76BnwuWSUgiss-D6c5lN42pJtUFCD1EJPQewJp1lbDgvl058pA3mnWmzcXOFjU1POr07xBMnepkmA3lOUlqxk3a8aEYs_O75_9FoPaGxJjBLK0uqKFBd9YbFPShCSysPaqmMPLkC2d96wzIbuAOp5KtpvZHDd9o6hsDobAP0ovhmtu7zQmmeCzwwsy27QHFM5_ntR4pcA5HpsZvbLCjWuePbkyyDRKMC6_W-g2whO1Twbp4kit1GWOqfhjqSGYc_UmKClZyMB2LYcOiuG_bPdwjvRylv_WsQSSUXjy_jzX9zLFTPgv5FnaQXgicbrNXYu6-oGpeeSIuL01rqw9y8skgEz8y2XnVaCH6RKETy0oc-GbcuCaRk_bDPKH_aVPqeiEdnwgyENx1T8UigTNjWDdnx8ztUM3G8JSC_enUI7DuW9j04i8pgcO-afg2i0I8"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    placa_formateada = placa
    if "-" not in placa and len(placa) == 6:
        placa_formateada = f"{placa[:3]}-{placa[3:]}"

    payload = {
        "placa": placa_formateada,
        "id_sede": int(id_sede),
        "id_puerta": int(id_puerta)
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    try:
                        response_data = await response.json()
                        logger.info(f"✓ API salida exitosa para placa {placa_formateada} (sede:{id_sede}, puerta:{id_puerta}): {response_data}")
                        return True, response_data
                    except Exception:
                        response_text = await response.text()
                        logger.info(f"✓ API salida exitosa para placa {placa_formateada}: {response_text}")
                        return True, response_text
                else:
                    error_text = await response.text()
                    logger.warning(f"⚠ API salida respondió con status {response.status} para placa {placa_formateada}: {error_text}")
                    return False, error_text
    except asyncio.TimeoutError:
        logger.error(f"✗ Timeout al marcar salida para placa {placa_formateada}")
        return False, "Timeout"
    except aiohttp.ClientError as e:
        logger.error(f"✗ Error de cliente HTTP al marcar salida para placa {placa_formateada}: {e}")
        return False, str(e)
    except Exception as e:
        logger.error(f"✗ Error inesperado al marcar salida para placa {placa_formateada}: {e}", exc_info=True)
        return False, str(e)


async def enviar_placa_segun_tipo(placa: str, id_sede: int, id_puerta: int, tipo_camara: str):
    """
    Envia la placa segun tipo de camara.
    - entrada: endpoint recibir
    - salida: endpoint marcar-salida
    """
    tipo_normalizado = (tipo_camara or "entrada").strip().lower()
    if tipo_normalizado == "salida":
        return await marcar_salida_api(placa, id_sede, id_puerta)
    return await enviar_placa_a_api(placa, id_sede, id_puerta)
