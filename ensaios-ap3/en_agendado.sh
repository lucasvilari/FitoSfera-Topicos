#!/usr/bin/env bash
# CT-28: reinício no meio da campanha, sem ninguém em casa. Às 14:29, encerra o registro
# serial e o reabre com --reiniciar, que dá um pulso em RTS (ligado ao EN na DevKit):
# para o ESP32, é o mesmo que apertar o botão. A hora fica em ensaios-ap3/diario.txt.
cd "$(dirname "$0")/.."
sleep $(( $(date -d '14:29:00' +%s) - $(date +%s) ))
pkill -INT -f '^.venv/bin/python -u ensaios-ap3/registrar_serial.py'
sleep 2
echo "$(date '+%F %T.%N') EN por pulso em RTS (reabrindo o registro serial)" >> ensaios-ap3/diario.txt
exec .venv/bin/python -u ensaios-ap3/registrar_serial.py --saida ensaios-ap3/campanha-serial.log --reiniciar
