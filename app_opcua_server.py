"""
===============================================================================
Módulo:      app_opcua_server.py
Descripción: Servidor OPC UA que modifica PlantaIndustrial y Robot1 y permite
             la lectura y escritura de sus variables.
Asignatura:  EOII
Autores:     Marc Martí Ochaita, Ian Francisco Garcia Ruiz
Fecha:       12-12-2026
===============================================================================
"""

# Imports
import time
import argparse
from asyncua import ua
from asyncua.sync import Server

# Variables globales
HOST_LOCAL = "127.0.0.1"
PUERTO_OPCUA = 4840
TIEMPO_EJECUCION_S = 0
PERIODO_ESPERA_S = 0.5
NAMESPACE_URI = "urn:freeopcua:python:server"
RUTA_ENDPOINT = "/freeopcua/server/"

# Variables iniciales
TEMP_AMBIENTE_INICIAL = 20.0
POS_X_INICIAL = 0.0
POS_Y_INICIAL = 0.0
BATERIA_INICIAL = 100.0
TEMP_MOTOR_INICIAL = 0.0
ESTADO_INICIAL = "SIN_DATOS"


# Función principal del servidor OPC UA
def run_opcua_server(port=PUERTO_OPCUA, runtime_sec=TIEMPO_EJECUCION_S):
    # Inicializar servidor y configurar endpoint y namespace
    server = Server()
    endpoint = f"opc.tcp://{HOST_LOCAL}:{port}{RUTA_ENDPOINT}"
    server.set_endpoint(endpoint)
    idx = server.register_namespace(NAMESPACE_URI)

    # Crear objeto PlantaIndustrial y su variable temperatura ambiente
    planta = server.nodes.objects.add_object(idx, "PlantaIndustrial")
    var_temp_amb = planta.add_variable(
        idx, "Temperatura", TEMP_AMBIENTE_INICIAL, ua.VariantType.Double
    )
    var_temp_amb.set_writable()

    # Crear Robot1 y sus variables
    robot1 = server.nodes.objects.add_object(idx, "Robot1")
    var_pos_x = robot1.add_variable(
        idx, "R1Pos_x", POS_X_INICIAL, ua.VariantType.Double
    )
    var_pos_y = robot1.add_variable(
        idx, "R1Pos_y", POS_Y_INICIAL, ua.VariantType.Double
    )
    var_bateria = robot1.add_variable(
        idx, "Bateria", BATERIA_INICIAL, ua.VariantType.Double
    )
    var_temp_motor = robot1.add_variable(
        idx, "TempMotor", TEMP_MOTOR_INICIAL, ua.VariantType.Double
    )
    var_estado = robot1.add_variable(
        idx, "Estado", ESTADO_INICIAL, ua.VariantType.String
    )

    # Activar write en las variables de Robot1
    var_pos_x.set_writable()
    var_pos_y.set_writable()
    var_bateria.set_writable()
    var_temp_motor.set_writable()
    var_estado.set_writable()

    # Arrancar el servidor OPC UA
    server.start()
    print(f"Servidor OPC UA escuchando en {endpoint} (namespace idx={idx})...")

    tiempo_inicio = time.time()
    try:
        while True:
            # Comprobar si se ha alcanzado el tiempo límite
            if runtime_sec > 0 and (time.time() - tiempo_inicio) >= runtime_sec:
                break
            time.sleep(PERIODO_ESPERA_S)
    except KeyboardInterrupt:
        print("\nServidor OPC UA detenido por el usuario.")
    finally:
        # Detener el servidor
        server.stop()
        print("Servidor OPC UA cerrado")


# Main
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor OPC UA del AGV")
    parser.add_argument(
        "--port", type=int, default=PUERTO_OPCUA, help="Puerto OPC UA de escucha"
    )
    parser.add_argument(
        "--runtime",
        type=int,
        default=TIEMPO_EJECUCION_S,
        help="Tiempo activo en segundos (0 = hasta Ctrl+C)",
    )

    args = parser.parse_args()
    run_opcua_server(port=args.port, runtime_sec=args.runtime)
