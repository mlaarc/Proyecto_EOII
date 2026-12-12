"""
===============================================================================
Módulo:      app_opcua_client.py
Descripción: Cliente OPC UA auxiliar que simula la temperatura ambiente de la
             planta y supervisa los cambios de estado de Robot1 cada 0.5 s.
Asignatura:  EOII
Autores:     Marc Martí Ochaita, Ian Francisco Garcia Ruiz
Fecha:       08-12-2026
===============================================================================
"""

# Imports
import argparse
import math
import time
from asyncua.sync import Client

# Variables globales
HOST_LOCAL = "127.0.0.1"
PUERTO_OPCUA = 4840
ITERACIONES = 360
PERIODO_MUESTREO_S = 0.5
NAMESPACE_URI = "urn:freeopcua:python:server"


# Función principal de escritura ambiental y lectura de Robot1
def monitorizar_celda_opcua(
    endpoint=f"opc.tcp://{HOST_LOCAL}:{PUERTO_OPCUA}/freeopcua/server/",
    num_iter=ITERACIONES,
):
    estados_vistos = []
    estado_anterior = None

    print(f"Conectando cliente OPC UA a {endpoint}...")
    with Client(endpoint) as client:
        idx = client.get_namespace_index(NAMESPACE_URI)
        objects = client.get_objects_node()

        # Obtener referencias a los nodos del servidor OPC UA
        nodo_temp_amb = objects.get_child([f"{idx}:PlantaIndustrial", f"{idx}:Temperatura"])
        nodo_pos_x = objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_x"])
        nodo_pos_y = objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_y"])
        nodo_bat = objects.get_child([f"{idx}:Robot1", f"{idx}:Bateria"])
        nodo_temp_mot = objects.get_child([f"{idx}:Robot1", f"{idx}:TempMotor"])
        nodo_estado = objects.get_child([f"{idx}:Robot1", f"{idx}:Estado"])

        contador = 0
        try:
            while num_iter == 0 or contador < num_iter:
                # Simular temperatura ambiente (~21.0 - 24.0 °C) y escribirla
                temp_ambiente = round(22.5 + 1.5 * math.sin(contador * 0.2), 2)
                nodo_temp_amb.write_value(float(temp_ambiente))

                # Leer variables de estado del robot
                pos_x = nodo_pos_x.read_value()
                pos_y = nodo_pos_y.read_value()
                bat = nodo_bat.read_value()
                temp_mot = nodo_temp_mot.read_value()
                estado_actual = str(nodo_estado.read_value())

                estados_vistos.append(estado_actual)

                if estado_anterior is not None and estado_actual != estado_anterior:
                    print(f"[CAMBIO ESTADO] Robot1: {estado_anterior} -> {estado_actual}")
                estado_anterior = estado_actual

                print(
                    f"[OPC UA Cliente] T_amb={temp_ambiente}C | Robot1 pos=({pos_x}, {pos_y}) "
                    f"bat={bat}% temp_motor={temp_mot}C estado={estado_actual}"
                )

                contador += 1
                time.sleep(PERIODO_MUESTREO_S)
        except KeyboardInterrupt:
            print("\nCliente OPC UA detenido por el usuario.")

    return estados_vistos


# Main
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Cliente OPC UA (sensor ambiental y lectura Robot1)")
    parser.add_argument("--port", type=int, default=PUERTO_OPCUA, help="Puerto del servidor OPC UA")
    parser.add_argument("--num-iter", type=int, default=ITERACIONES, help="Número de ciclos (0 = sin fin)")
    args = parser.parse_args()

    url = f"opc.tcp://{HOST_LOCAL}:{args.port}/freeopcua/server/"
    lista_estados = monitorizar_celda_opcua(endpoint=url, num_iter=args.num_iter)
    print(f"Total de lecturas de estado registradas: {len(lista_estados)}")
