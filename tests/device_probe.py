"""Use an isolated D-Bus with a simulated adapter. Never talk to real hardware."""
import os
import subprocess as sp
import unittest

import dbus
from dbusmock import DBusTestCase


class Devices(DBusTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.start_system_bus()

    def test_bluez_client(self):
        self.assertNotEqual(os.getuid(), 0)
        fixture, obj = self.spawn_server_template("bluez5", {}, stdout=sp.DEVNULL)
        self.addCleanup(fixture.wait, timeout=10)
        self.addCleanup(fixture.terminate)
        bluez = dbus.Interface(obj, "org.bluez.Mock")
        address = "02:00:00:00:01:02"
        bluez.AddAdapter("hci0", "KLART-Probe")
        bluez.AddDevice("hci0", address, "KLART-Headset")

        def client(*args):
            return sp.check_output(["bluetoothctl", *args], text=True, timeout=8)

        self.assertIn("KLART-Probe", client("list"))
        self.assertIn(address, client("devices"))
        self.assertIn("KLART-Headset", client("info", address))
        print("PASS bluetoothctl enumerates a simulated BlueZ controller and headset")


if __name__ == "__main__":
    unittest.main()
