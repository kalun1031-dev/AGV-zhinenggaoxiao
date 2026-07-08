import serial, time, glob
ports = sorted(glob.glob('/dev/ttyUSB*')) + sorted(glob.glob('/dev/ttyACM*'))
print('扫描 {} 个端口...'.format(len(ports)))
mcount = 0
scount = 0
for p in ports:
    try:
        s = serial.Serial(p, 115200, timeout=0.3)
        s.write(bytes([1, 0x3A, 0x6B]))
        time.sleep(0.25)
        n = s.in_waiting
        b = s.read(n) if n else b''
        if b and len(b) >= 4 and b[1] == 0x3A:
            f = b[2]
            print('{} -> MOTOR en={} reached={} stall={}'.format(p, f & 1, (f >> 1) & 1, (f >> 2) & 1))
            mcount += 1
        else:
            s.write(bytes([0x39, 0x22, 0x0A, 0x00, 0x0A, 0x00, 0x0A, 0x00, 0xFF]))
            time.sleep(1.5)
            n2 = s.in_waiting
            b2 = s.read(n2) if n2 else b''
            h2 = b2.hex() if b2 else 'no'
            if '39ffff39' in h2:
                print('{} -> STM32'.format(p))
                scount += 1
            elif '40ffff40' in h2:
                print('{} -> STM32(rotate)'.format(p))
                scount += 1
            elif h2 == 'no':
                print('{} -> EMPTY'.format(p))
            else:
                print('{} -> {}'.format(p, h2[:30]))
        s.close()
    except Exception as e:
        print('{} -> ERR:{}'.format(p, str(e)[:35]))
print('')
print('MOTOR={} STM32={} CAMERA=/dev/video0'.format(mcount, scount))
print('DONE')
