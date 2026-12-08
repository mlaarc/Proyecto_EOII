"""
===============================================================================
Módulo:      app_tcp_concurrency.py
Descripción: Servidor TCP concurrente multihilo que recibe datos JSON del
             AGV, evalúa umbrales de alarma,
             responde con mensajes ACK/NACK e incluye modo self-test.
Asignatura:  EOII
Autores:     Marc Martí Ochaita, Ian Francisco Garcia Ruiz
Fecha:       08-12-2026
===============================================================================
"""

# Imports
import socket
import threading
import json
import argparse
import time

# Variables globales
HOST_LOCAL = "127.0.0.1"
PUERTO_TCP = 5000
ITERACIONES = 360

# Constantes de configuración del servidor TCP
BUFFER_TCP_BYTES = 1024
BACKLOG_CONEXIONES = 5
UMBRAL_TEMP_ALTA = 40.0
UMBRAL_BATERIA_BAJA = 20.0

# Constantes de test
CLIENTES_TEST = 3
ITERACIONES_TEST = 5
DELAY_PROCESO = 0.0
TIMEOUT_SOCKET_TEST_S = 5.0


# Función de evaluación de los datos del AGV
def evaluate_status(trama):
    temp_motor = float(trama.get("temp_motor", 0.0))
    battery = float(trama.get("battery", 100.0))

    # Comprobar umbrales de temperatura y batería
    if temp_motor > UMBRAL_TEMP_ALTA:
        return "ALARM_HIGH_TEMP"
    elif battery < UMBRAL_BATERIA_BAJA:
        return "ALARM_LOW_BATTERY"
    else:
        return "NORMAL"


# Clase principal del servidor TCP concurrente
class MultithreadedTCPApp:
    def __init__(self, port=PUERTO_TCP, num_iter=ITERACIONES, process_delay=DELAY_PROCESO):
        # Inicializa atributos de configuración del TCP
        self.port = port
        self.num_iter = num_iter
        self.process_delay = process_delay
        self.lock = threading.Lock()
        self.total_tramas_procesadas = 0
        self.total_alarmas = 0

    def _log(self, mensaje):
        # Impresión sincronizada entre hilos
        with self.lock:
            print(mensaje)

    def client_handler_thread(self, conn, addr):
        # Atender de forma independiente a cada cliente TCP
        self._log(f"Cliente TCP conectado: {addr}")
        buffer_tcp = ""
        contador = 0

        try:
            while self.num_iter == 0 or contador < self.num_iter:
                # Acumular fragmentos recibidos hasta completar una línea
                while "\n" not in buffer_tcp:
                    trozo = conn.recv(BUFFER_TCP_BYTES).decode("utf-8")
                    if not trozo:
                        return
                    buffer_tcp += trozo

                linea, buffer_tcp = buffer_tcp.split("\n", 1)
                linea = linea.strip()
                if not linea:
                    continue

                # Simular carga de procesamiento si se configuró (--process-delay)
                if self.process_delay > 0:
                    time.sleep(self.process_delay)

                # Decodificar JSON, evaluar estado y crear respuesta ACK/NACK
                try:
                    trama = json.loads(linea)
                    estado = evaluate_status(trama)
                    ack = {
                        "status": "ACK",
                        "robot_id": trama.get("robot_id", "ROBOT_AGV_01"),
                        "seq": trama.get("seq", 0),
                        "server_status": estado,
                    }
                    with self.lock:
                        self.total_tramas_procesadas += 1
                        if estado.startswith("ALARM_"):
                            self.total_alarmas += 1
                except (json.JSONDecodeError, ValueError, TypeError):
                    ack = {"status": "NACK", "reason": "INVALID_JSON"}

                # Enviar respuesta serializada terminada en salto de línea
                conn.sendall((json.dumps(ack) + "\n").encode("utf-8"))
                self._log(f"[{addr}] Enviado: {ack}")
                contador += 1
        finally:
            # Cerrar socket del cliente al finalizar
            conn.close()
            self._log(f"Cliente TCP desconectado: {addr}")

    def run_application(self):
        # Crear, configurar y conectar el socket servidor TCP
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((HOST_LOCAL, self.port))
        server_socket.listen(BACKLOG_CONEXIONES)
        self._log(f"Servidor TCP escuchando en {HOST_LOCAL}:{self.port}...")

        try:
            while True:
                # Aceptar nueva conexión entrante y lanzar un hilo para atenderla
                conn, addr = server_socket.accept()
                hilo = threading.Thread(target=self.client_handler_thread, args=(conn, addr), daemon=True)
                hilo.start()
        except KeyboardInterrupt:
            self._log("\nServidor TCP detenido.")
        finally:
            # Liberar el socket principal
            server_socket.close()


# Cliente individual empleado durante el modo de test
def _cliente_prueba_worker(client_idx, port, num_mensajes, resultados, lock):
    robot_id = f"ROBOT_AGV_0{client_idx + 1}"
    acks_ok = 0

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(TIMEOUT_SOCKET_TEST_S)
        sock.connect((HOST_LOCAL, port))
        lector = sock.makefile("r", encoding="utf-8")

        for seq in range(1, num_mensajes + 1):
            # Alternar valores normales y de alarma para verificar evaluación
            temp = 42.5 if seq % 3 == 0 else 35.0
            bat = 15.0 if seq % 4 == 0 else 85.0
            trama = {
                "robot_id": robot_id,
                "seq": seq,
                "pos_x": float(client_idx),
                "pos_y": float(seq),
                "battery": bat,
                "temp_motor": temp,
                "status": "MOVING",
            }
            sock.sendall((json.dumps(trama) + "\n").encode("utf-8"))
            respuesta = lector.readline()
            if respuesta:
                ack = json.loads(respuesta)
                if ack.get("status") == "ACK" and ack.get("seq") == seq:
                    acks_ok += 1

        lector.close()

    with lock:
        resultados[robot_id] = acks_ok


# Función de autoprueba concurrente (--self-test) con múltiples clientes
def run_self_test(port=PUERTO_TCP, num_clients=CLIENTES_TEST, num_iter=ITERACIONES_TEST, process_delay=DELAY_PROCESO):
    servidor = MultithreadedTCPApp(port=port, num_iter=num_iter, process_delay=process_delay)
    hilo_servidor = threading.Thread(target=servidor.run_application, daemon=True)
    hilo_servidor.start()

    # Esperar a que el socket servidor escuche
    time.sleep(0.2)

    resultados = {}
    lock = threading.Lock()
    hilos_clientes = []
    inicio = time.perf_counter()

    for i in range(num_clients):
        hilo = threading.Thread(
            target=_cliente_prueba_worker,
            args=(i, port, num_iter, resultados, lock),
        )
        hilos_clientes.append(hilo)
        hilo.start()

    for hilo in hilos_clientes:
        hilo.join()

    duracion = time.perf_counter() - inicio
    total_esperados = num_clients * num_iter
    total_recibidos = sum(resultados.values())

    print("\n--- Resumen Self-Test TCP Concurrente ---")
    print(f"Clientes concurrentes : {num_clients}")
    print(f"Mensajes por cliente  : {num_iter}")
    print(f"ACKs válidos totales  : {total_recibidos}/{total_esperados}")
    print(f"Alarmas evaluadas     : {servidor.total_alarmas}")
    print(f"Tiempo total          : {duracion:.3f} s")

    return total_recibidos == total_esperados


# Main
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor TCP concurrente de control (EOII)")
    parser.add_argument("--port", type=int, default=PUERTO_TCP, help="Puerto TCP de escucha")
    parser.add_argument("--num-iter", type=int, default=ITERACIONES, help="Tramas por cliente (0 = sin fin)")
    parser.add_argument("--process-delay", type=float, default=DELAY_PROCESO, help="Retardo simulado por trama (s)")
    parser.add_argument("--self-test", action="store_true", help="Ejecuta prueba automática con clientes concurrentes")
    parser.add_argument("--clients", type=int, default=CLIENTES_TEST, help="Número de clientes en --self-test")

    args = parser.parse_args()

    if args.self_test:
        iter_test = args.num_iter if args.num_iter != ITERACIONES else ITERACIONES_TEST
        run_self_test(
            port=args.port,
            num_clients=args.clients,
            num_iter=iter_test,
            process_delay=args.process_delay,
        )
    else:
        app = MultithreadedTCPApp(port=args.port, num_iter=args.num_iter, process_delay=args.process_delay)
        app.run_application()
