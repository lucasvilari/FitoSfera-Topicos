"""Registra uma rega no nó pelo BLE do notebook, como o aplicativo faz: escreve o comando 03.

Conecta, assina a leitura (o nó mede na hora), escreve [0x03], pede uma leitura com 01
e mostra a chance antes e depois. Rodar com o gravador parado (um central por vez).

    python ensaios-ap3/registrar_rega.py
"""

import asyncio
import sys
import time

from bleak import BleakClient, BleakScanner

sys.path.insert(0, "gravador")
import protocolo  # noqa: E402


async def main():
    no = await BleakScanner.find_device_by_filter(
        lambda d, a: a.local_name == protocolo.NOME_BLE or protocolo.UUID_SERVICO in a.service_uuids, timeout=30)
    if not no:
        raise SystemExit("nó não encontrado")
    pacotes = asyncio.Queue()
    async with BleakClient(no, timeout=20) as cliente:
        await cliente.start_notify(protocolo.UUID_LEITURA, lambda _c, d: pacotes.put_nowait(bytes(d)))
        antes = protocolo.decodificar(await asyncio.wait_for(pacotes.get(), 10))
        print(f"{time.strftime('%H:%M:%S')} antes: seq={antes['seq']} prob={antes.get('prob_pct')}")
        await cliente.write_gatt_char(protocolo.UUID_COMANDO, bytes([protocolo.CMD_REGOU]), response=True)
        print(f"{time.strftime('%H:%M:%S')} comando 03 escrito")
        await asyncio.sleep(2)
        await cliente.write_gatt_char(protocolo.UUID_COMANDO, bytes([protocolo.CMD_MEDIR_AGORA]), response=True)
        depois = protocolo.decodificar(await asyncio.wait_for(pacotes.get(), 10))
        print(f"{time.strftime('%H:%M:%S')} depois: seq={depois['seq']} prob={depois.get('prob_pct')}")
        for p in (antes, depois):
            await cliente.write_gatt_char(protocolo.UUID_COMANDO, protocolo.comando_confirmar(p["seq"]), response=True)


asyncio.run(main())
