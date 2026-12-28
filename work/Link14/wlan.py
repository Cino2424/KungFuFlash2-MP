#!/usr/bin/env python3
"""WLAN eines DevKit oder S3 mit Link128 ueber USB eintragen und speichern.

Das Passwort geht nur ueber das USB-Kabel, es wird nicht angezeigt oder abgelegt.
"""
import argparse, getpass, glob, re, sys, time
try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit('Es fehlt pyserial. Einmal eingeben: ' + ('py' if sys.platform == 'win32' else 'python3') + ' -m pip install pyserial')


class Board:
    def __init__(self, port):
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, 115200, .05
        self.s.dtr = self.s.rts = False
        self.s.open()

    def reset(self):
        self.s.rts = True
        time.sleep(.15)
        self.s.reset_input_buffer()
        self.s.rts = False

    def wait(self, words, seconds, poke=b''):
        got, end = '', time.time() + seconds
        while time.time() < end:
            if poke:
                self.s.write(poke)
            got += self.s.read(512).decode('latin1')
            for w in words:
                if w in got:
                    return w, got
        return None, got

    def ask(self, text, words, seconds=5):
        self.s.write(text.encode('ascii') + b'\r')
        return self.wait(words, seconds)

    def setup(self):
        self.reset()
        if not self.wait(['RESET: '], 6)[0]:
            sys.exit('Das Board meldet sich nicht. Steckt es am USB-Kabel?')
        if not self.wait(['USB SETUP'], 3, b'\r')[0]:
            sys.exit('Die Firmware kennt die Einrichtung ueber USB nicht.')
        time.sleep(.2)
        self.s.reset_input_buffer()


def main():
    a = argparse.ArgumentParser(description='WLAN ueber USB eintragen')
    a.add_argument('--port')
    port = a.parse_args().port
    if not port:
        if sys.platform == 'darwin':
            ports = glob.glob('/dev/cu.wchusb*') + glob.glob('/dev/cu.usb*')
        else:       # COM3 oder /dev/ttyUSB0, ohne die Schnittstellen, die nicht am USB haengen
            ports = [p.device for p in list_ports.comports() if p.vid is not None]
        if len(ports) != 1:
            sys.exit('Bitte mit --port angeben, gefunden: ' + (', '.join(ports) or 'keiner'))
        port = ports[0]
    plain = lambda t: all(32 <= ord(c) <= 126 for c in t)
    name = input('WLAN-Name (2,4 GHz): ')
    if not 1 <= len(name) <= 32 or not plain(name):
        sys.exit('Name: 1 bis 32 Zeichen, keine Umlaute.')
    key = getpass.getpass('Passwort (bleibt unsichtbar): ')
    if key and not 8 <= len(key) <= 63 or not plain(key):
        sys.exit('Passwort: 8 bis 63 Zeichen, keine Umlaute.')
    b = Board(port)
    b.setup()
    if b.ask('AT+WIFI=1', ['WIFI ON', 'FAILED'], 10)[0] != 'WIFI ON':
        sys.exit('WLAN laesst sich nicht einschalten.')
    time.sleep(.3)
    if not b.ask('AT+JOIN=' + name, ['KEY ('])[0] or not b.ask(key, ['JOINING'])[0]:
        sys.exit('Anmeldung nicht angenommen.')
    print('Verbinde ...')
    ip = None
    for _ in range(15):
        time.sleep(2)
        b.s.reset_input_buffer()
        ip = re.search(r'\d+\.\d+\.\d+\.\d+', b.ask('AT+IP', ['NO WIFI'], 1)[1])
        if ip:
            break
    if not ip:
        b.reset()
        sys.exit('Keine Verbindung. Name, Passwort und 2,4 GHz pruefen. Nichts gespeichert.')
    if b.ask('AT+SAVE', ['NETWORK SAVED', 'FAILED', 'FIRST JOIN'])[0] != 'NETWORK SAVED':
        sys.exit('Speichern fehlgeschlagen.')
    b.reset()
    print('Fertig. Gespeichert, Adresse des ESP: ' + ip[0])


if __name__ == '__main__':
    main()
