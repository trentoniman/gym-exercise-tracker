import time
import math
import machine

led = machine.Pin(8, machine.Pin.OUT)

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



MPUi2c = machine.I2C(0, sda=machine.Pin(5), scl=machine.Pin(6), freq=400000)

mpu = MPU6050(MPUi2c)

saved_data = []

in_set = False

is_moving = 0
not_moving = 0

while True:
    data = mpu.get_values()
    dataX = data["accel"][0] * 9.81
    dataY = data["accel"][1] * 9.81
    dataZ = data["accel"][2] * 9.81

    pitch = math.atan2(-dataX, (dataY*dataY + dataZ*dataZ)**0.5)
    roll = math.atan2(dataY, dataZ)

    linearX = dataX - (-9.81 * math.sin(pitch))
    linearY = dataY - (9.81 * math.sin(roll) * math.cos(pitch))
    linearZ = dataZ - (9.81 * math.cos(roll) * math.cos(pitch))

    vertical_accel = (linearX * (-math.sin(pitch)) + linearY * (math.sin(roll) * math.cos(pitch)) + linearZ * (math.cos(roll) * math.cos(pitch)))

    magnitude_accel = (dataX**2 + dataY**2 + dataZ**2)**0.5

    print(vertical_accel)

    if vertical_accel > 0.5:
        print("UP")
    elif vertical_accel < -0.5:
        print("DOWN")


    #print("Gyro:  gx={:.2f}°, gy={:.2f}°, gz={:.2f}°".format(*data["gyro"]))
    #print("Temp:  {:.1f}°C\n".format(data["temp"]))

    time.sleep(.05)
