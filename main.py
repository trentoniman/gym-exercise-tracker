import time
import machine
import ubluetooth
import struct

led = machine.Pin(8, machine.Pin.OUT)

saved_data = []

in_set = False
send_data = False

#MPU6050 Library
class MPU6050:
    def __init__(self, i2c, addr=0x68):
        self.i2c = i2c
        self.addr = addr
        #wake up from sleep
        self.i2c.writeto_mem(self.addr, 0x6B, b'\x00')

    def _read_word(self, reg):
        data = self.i2c.readfrom_mem(self.addr, reg, 2)
        value = (data[0] << 8) | data[1]
        if value > 32767:
            value -= 65536
        return value

    def get_values(self):
        # Read raw accelerometer data (Registers 0x3B to 0x40)
        # Default full-scale range is +/- 2g (16384 LSB/g)
        ax = self._read_word(0x3B) / 16384.0
        ay = self._read_word(0x3D) / 16384.0
        az = self._read_word(0x3F) / 16384.0

        # Read raw temperature data (Registers 0x41 to 0x42)
        raw_temp = self._read_word(0x41)
        temp = (raw_temp / 340.0) + 36.53

        # Read raw gyroscope data (Registers 0x43 to 0x48)
        # Default full-scale range is +/- 250 deg/s (131 LSB/deg/s)
        gx = self._read_word(0x43) / 131.0
        gy = self._read_word(0x45) / 131.0
        gz = self._read_word(0x47) / 131.0

        return {
            "accel": (ax, ay, az),
            "temp": temp,
            "gyro": (gx, gy, gz)
        }

#Bluetooth Low Energy (BLE) setup
ble = ubluetooth.BLE()
ble.active(True)

conn_handle = None

print("BLE active:", ble.active())

SERVICE_UUID = ubluetooth.UUID("135962ca-9655-11f1-a16c-325096b39f47")
CHARACTERISTIC_UUID = ubluetooth.UUID("19cb57f8-9655-11f1-8831-325096b39f47")

_IRQ_CENTRAL_CONNECT = 1
_IRQ_CENTRAL_DISCONNECT = 2
_IRQ_GATTS_WRITE = 3

def advertise():

    name = "GymTracker"

    payload = bytearray()

    payload += struct.pack(
        "BB",
        len(name) + 1,
        0x09
    )

    payload += name.encode()

    ble.gap_advertise(
        100000,
        adv_data=payload
    )

    print("Advertising...")

CHARACTERISTIC = (CHARACTERISTIC_UUID, ubluetooth.FLAG_READ | ubluetooth.FLAG_WRITE | ubluetooth.FLAG_NOTIFY)

SERVICE = (SERVICE_UUID,(CHARACTERISTIC,))

((value_handle,),) = ble.gatts_register_services((SERVICE,))

def bluetooth_irq(event, data):
    global conn_handle
    global in_set
    global send_data
    if event == _IRQ_CENTRAL_CONNECT:
        
        conn_handle, addr_type, addr = data
        print("Phone connected")

    elif event == _IRQ_CENTRAL_DISCONNECT:
        conn_handle, addr_type, addr = data
        print("Phone disconnected")

        conn_handle = None

        advertise()

    elif event == _IRQ_GATTS_WRITE:
        conn_handle, attr_handle = data

        if attr_handle == value_handle:
            message = ble.gatts_read(value_handle)

            print("Received:", message)
            #Handle received message
            if message == b"START":
                saved_data.clear()
                send_data = False

                print("Starting set...")
                led.value(1)
                
                in_set = True
            elif message == b"STOP":
                print("Stopping set...")
                led.value(0)

                in_set = False
                send_data = True

ble.irq(bluetooth_irq)
advertise()

MPUi2c = machine.I2C(0, sda=machine.Pin(5), scl=machine.Pin(6), freq=400000)

mpu = MPU6050(MPUi2c)

while True:
    #Get movement data and convert to m/s^2
    data = mpu.get_values()
    dataX = data["accel"][0] * 9.81
    dataY = data["accel"][1] * 9.81
    dataZ = data["accel"][2] * 9.81

    gx = data["gyro"][0]
    gy = data["gyro"][1]
    gz = data["gyro"][2]

    print("Accel:  ax={:.2f} m/s², ay={:.2f} m/s², az={:.2f} m/s²".format(dataX, dataY, dataZ))

    if in_set:
        timestamp = time.ticks_ms()
        saved_data.append((timestamp, dataX, dataY, dataZ, gx, gy, gz))

    #Append data to list if set is currently going.
    if send_data:
        print("Sending data to phone...")

        for entry in saved_data:
            timestamp, ax, ay, az, gx, gy, gz = entry

            packet = struct.pack("<hhhhhh", timestamp, int(ax)*100, int(ay)*100, int(az)*100, int(gx)*100, int(gy)*100, int(gz)*100)

            ble.gatts_notify(conn_handle, value_handle, packet)

            time.sleep(0.05)

        saved_data.clear()
        send_data = False

        print("Data sent and cleared.")


    time.sleep(.05)
