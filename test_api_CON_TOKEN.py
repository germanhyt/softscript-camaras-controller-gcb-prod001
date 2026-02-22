#!/usr/bin/env python3
"""
Script de prueba para la API del estacionamiento
Permite probar el endpoint antes de integrar con el sistema principal
"""
import asyncio
import aiohttp
import sys

async def test_api(placa: str, id_sede: int = 1, id_puerta: int = 1):
    """
    Prueba la API con datos de ejemplo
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
    
    print(f"\n{'='*60}")
    print(f"PROBANDO API DEL ESTACIONAMIENTO")
    print(f"{'='*60}")
    print(f"URL: {url}")
    print(f"Headers: Authorization: Bearer {token[:50]}...")
    print(f"Payload: {payload}")
    print(f"{'='*60}\n")
    
    try:
        async with aiohttp.ClientSession() as session:
            print("Enviando petición...")
            async with session.post(url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                print(f"Status Code: {response.status}")
                print(f"Headers: {dict(response.headers)}")
                
                if response.status == 200:
                    try:
                        response_data = await response.json()
                        print(f"\n✓ ÉXITO - Respuesta JSON:")
                        print(f"{response_data}")
                    except:
                        response_text = await response.text()
                        print(f"\n✓ ÉXITO - Respuesta texto:")
                        print(f"{response_text}")
                else:
                    error_text = await response.text()
                    print(f"\n✗ ERROR - Status {response.status}")
                    print(f"Respuesta: {error_text}")
                    
    except asyncio.TimeoutError:
        print("\n✗ ERROR - Timeout (más de 10 segundos)")
    except aiohttp.ClientError as e:
        print(f"\n✗ ERROR - Cliente HTTP: {e}")
    except Exception as e:
        print(f"\n✗ ERROR - Inesperado: {e}")
    
    print(f"\n{'='*60}\n")

async def main():
    """
    Ejecuta pruebas de ejemplo
    """
    if len(sys.argv) > 1:
        # Usar argumentos de línea de comandos
        placa = sys.argv[1]
        id_sede = int(sys.argv[2]) if len(sys.argv) > 2 else 1
        id_puerta = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        await test_api(placa, id_sede, id_puerta)
    else:
        # Pruebas predefinidas
        print("Ejecutando pruebas con datos de ejemplo...")
        print("(Usa: python test_api.py PLACA [ID_SEDE] [ID_PUERTA] para pruebas personalizadas)\n")
        
        # Test 1: Formato con guión
        await test_api("MMM-903", 1, 1)
        await asyncio.sleep(1)
        
        # Test 2: Formato sin guión (se formateará automáticamente)
        await test_api("ABC123", 1, 2)
        await asyncio.sleep(1)
        
        # Test 3: Diferente sede y puerta
        await test_api("XYZ-789", 2, 3)

if __name__ == "__main__":
    asyncio.run(main())
