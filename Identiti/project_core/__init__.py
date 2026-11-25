"""
Inicializador del núcleo Django para Identiti (Carnets Grupo Nouma).
Habilita PyMySQL automáticamente como reemplazo puro en Python de MySQLdb
para máxima compatibilidad con CloudLinux / cPanel en HostingSSI.
"""
try:
    import pymysql

    pymysql.install_as_MySQLdb()
except ImportError:
    pass

