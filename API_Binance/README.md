# API_Binance — Panel Corporativo de Movimientos Binance (cPanel)

Módulo aislado para Grupo Nouma que sincroniza saldos y movimientos de Binance hacia una base de datos MySQL de cPanel y los visualiza en un panel web protegido por login.

## Despliegue en cPanel

1. **Verificar conectividad desde la Terminal de cPanel:**
   ```bash
   curl -s https://api.binance.com/api/v3/time
   curl -s https://api.ipify.org
   ```
   Si el primer comando devuelve `serverTime`, tu servidor tiene acceso directo a Binance Global. Agrega la IP obtenida en el segundo comando a la lista blanca de tu API Key en Binance (solo permiso **Enable Reading**).

2. **Base de datos MySQL:**
   - Crea una base de datos y usuario en **Bases de datos MySQL** de cPanel con todos los privilegios.
   - Importa `schema_mysql.sql` en phpMyAdmin.

3. **Setup Python App en cPanel:**
   - Python: `3.10` o `3.11`
   - Application root: `public_html/API_Binance` (o la ruta elegida)
   - Application URL: `gruponouma.com/API_Binance`
   - Application startup file: `passenger_wsgi.py`
   - Application Entry point: `application`
   - Instala dependencias con `requirements.txt` y copia `.env.example` a `.env` con permisos `600`.

4. **Usuario inicial y backfill:**
   ```bash
   python create_admin.py
   python sync_worker.py --mode backfill
   ```

5. **Cron Jobs en cPanel** (ajusta la ruta de tu virtualenv):
   ```cron
   */2 * * * * /home/TU_USUARIO/virtualenv/public_html/API_Binance/3.11/bin/python /home/TU_USUARIO/public_html/API_Binance/sync_worker.py --mode fast >/dev/null 2>&1
   */5 * * * * /home/TU_USUARIO/virtualenv/public_html/API_Binance/3.11/bin/python /home/TU_USUARIO/public_html/API_Binance/sync_worker.py --mode medium >/dev/null 2>&1
   0 * * * * /home/TU_USUARIO/virtualenv/public_html/API_Binance/3.11/bin/python /home/TU_USUARIO/public_html/API_Binance/sync_worker.py --mode snapshot >/dev/null 2>&1
   */30 * * * * /home/TU_USUARIO/virtualenv/public_html/API_Binance/3.11/bin/python /home/TU_USUARIO/public_html/API_Binance/sync_worker.py --mode fiat >/dev/null 2>&1
   ```
