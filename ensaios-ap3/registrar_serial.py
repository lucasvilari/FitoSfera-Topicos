"""Registra a serial do nó com a hora do notebook em cada linha (CT-28).

Abre a porta com DTR e RTS soltos (ativos, eles seguram o ESP32 em reset) e,
se pedido, dá um pulso em EN para o registro começar no boot. Encerrar com
kill -INT ou kill -TERM.

    python ensaios-ap3/registrar_serial.py --saida ensaios-ap3/campanha-serial.log --reiniciar
"""

import argparse
import signal
import time

import serial


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--porta", default="/dev/ttyUSB0")
    parser.add_argument("--saida", required=True)
    parser.add_argument("--reiniciar", action="store_true", help="pulso em EN antes de começar")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    porta = serial.Serial()
    porta.port, porta.baudrate, porta.timeout = args.porta, 115200, 1
    porta.dtr = porta.rts = False
    porta.open()
    if args.reiniciar:
        porta.rts = True
        time.sleep(0.15)
        porta.rts = False
    with open(args.saida, "a", encoding="utf-8") as log:
        log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} ## inicio do registro\n")
        log.flush()
        try:
            while True:
                bruta = porta.readline()
                if not bruta:
                    continue
                linha = bruta.decode("utf-8", "replace").rstrip("\r\n")
                log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {linha}\n")
                log.flush()
        except KeyboardInterrupt:
            log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} ## fim do registro\n")


if __name__ == "__main__":
    main()
