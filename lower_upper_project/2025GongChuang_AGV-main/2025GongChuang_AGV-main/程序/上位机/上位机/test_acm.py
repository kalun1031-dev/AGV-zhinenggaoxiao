import serial, time
for p in ['/dev/ttyACM0','/dev/ttyACM1','/dev/ttyACM2','/dev/ttyACM3']:
    s=serial.Serial(p,115200,timeout=0)
    s.write(bytes([1,0x3A,0x6B]))
    s.flush()
    start=time.time()
    while time.time()-start<0.5:
        n=s.in_waiting
        if n:
            d=s.read(n)
            print(p,'MOTOR:',d.hex())
            break
        time.sleep(0.02)
    else:
        print(p,'no motor')
    s.close()
