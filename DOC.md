He realizado un programa para la deteccion de placas vehiculares y está  dividido en dos. La primera es toda la parte de preprocesamiento de la placa y la segunda viene a ser la ejecuacion misma del programa con bigquery, y el envio de datos a bigquery. Luego de haber detectado la placa y guardarla en bigquery ejecutamos la siguiente API.


Coordenadas: (31, 80)
Coordenadas: (1894, 82)
Coordenadas: (1894, 990)
Coordenadas: (38, 983)

rtsp://usuario:contraseña@+-:554/stream1





Get-NetNeighbor | Where-Object { $_.State -he "Unreachable" } | Sort-Object LinkLayerAddress | Format-Table IPAddress, LinkLayerAddress, State -AutoSize


Planificamos no modificamos
Ahora en base la detección de placas realizado con la api correspondiente para el envío de datos que se hizo con la siguiente api 
"
  url = "https://admin.estacionamiento.gcbprojects.site/api/v1/placa-camara/recibir"
    
    # Token de autorización
    token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJhdWQiOiIwMTliMjNiYS02ZTVjLTcyM2UtYTVmYi05MDEzMGRhMmFlY2UiLCJqdGkiOiJlMjQ3MzU3MjRhM2M3ZTQyODg2OWMyMzhlMzhkZjM1MzZkYzU1MzBkNDRiZDRmMTQyMDYwMTljMjZkMDc4N2ZmYjdkMTIzNzdhMzNjMTE5ZiIsImlhdCI6MTc3MDMyNjczNy45NTM0OTYsIm5iZiI6MTc3MDMyNjczNy45NTM1MTYsImV4cCI6MTgwMTg2MjczNy45MzQ3MDQsInN1YiI6IjE1Iiwic2NvcGVzIjpbXX0.0V7ZcdwcY1MsTwtcDv4LHNnFjR__7yFPA4S9vRtGboOCse9TSar9Uyf3-ygdDBBAvaZ7iu2wp1b3Yo2e2UQhQn02RGr0AGfgEfwtYLTDNOemZWjS-FMw5ENqhMATbaFxbs2sx4Oy2OpmJ6bwE1Z21q3bTVvVfZBf6jsJ6B3silJw8dQKz6ndRtWoioLfUPTmY_TQ9Pl2BT8IKchJXTEuGu3fPAdDAsS4JuPqbt9aSUhg76BnwuWSUgiss-D6c5lN42pJtUFCD1EJPQewJp1lbDgvl058pA3mnWmzcXOFjU1POr07xBMnepkmA3lOUlqxk3a8aEYs_O75_9FoPaGxJjBLK0uqKFBd9YbFPShCSysPaqmMPLkC2d96wzIbuAOp5KtpvZHDd9o6hsDobAP0ovhmtu7zQmmeCzwwsy27QHFM5_ntR4pcA5HpsZvbLCjWuePbkyyDRKMC6_W-g2whO1Twbp4kit1GWOqfhjqSGYc_UmKClZyMB2LYcOiuG_bPdwjvRylv_WsQSSUXjy_jzX9zLFTPgv5FnaQXgicbrNXYu6-oGpeeSIuL01rqw9y8skgEz8y2XnVaCH6RKETy0oc-GbcuCaRk_bDPKH_aVPqeiEdnwgyENx1T8UigTNjWDdnx8ztUM3G8JSC_enUI7DuW9j04i8pgcO-afg2i0I8

",
ahora vamos ejecutar otra api con la siguiente api https://admin.estacionamiento.gcbprojects.site/v1/placa-camara/marcar-salida, esto con la misma clave token generado,

la idea es que habrá una cam configurada de entrada y otra de salida





rtsp://refugio:refugio@192.168.21.30:554/stream1
rtsp://refugio:refugio@192.168.21.25:554/stream1
rtsp://refugio:refugio@192.168.21.201:554/stream1

