from micropython import const
import asyncio
import aioble
import bluetooth
import struct
import machine
import time
import dht

print("initializing DHT11 sensor at pin 4")
#initialize a pin using dht library.
dht11 = dht.DHT11(machine.Pin(4))
#rest device to allow voltage stabilization
time.sleep(2)

#initialize UUID's using bluetooth library
_AGSTA_SERVICE_UUID = bluetooth.UUID('9ea58995-8bf4-4f4f-a1bf-f5d4fddc4f8f')
_BLE_DHT11_TEMP_UUID = bluetooth.UUID('19b10001-e8f2-537e-4f6c-d104768a1218')
_BLE_DHT11_HUM_UUID = bluetooth.UUID('705f5c63-8648-4ece-8044-6ebc0cbf52d7')
#bluetooth broadcasting interval
_ADV_INTERVAL_US = 250_000
#define asynchronous input-output service and characteristics at specified UUID's
_AGSTA_service = aioble.Service(_AGSTA_SERVICE_UUID)
_dht11_TEMP = aioble.Characteristic(_AGSTA_service, _BLE_DHT11_TEMP_UUID, read=True, notify = True)
_dht11_HUM = aioble.Characteristic(_AGSTA_service, _BLE_DHT11_HUM_UUID, read=True, notify = True)
#register services
aioble.register_services(_AGSTA_service)
#encode data into utf-8
def _encode_data(data):
    return str(data).encode('utf-8')
#decode and format data
def _decode_data(data):
    try:
        if data is not None:
            return data.decode('utf-8').strip()
        
    except Exception as e:
        print("error decoding: ", e)
#read dht11 sensor, encapsulate/package data, and send it to specified characteristics    
async def dht_read():
    while True:
        try:
            #meaure temp. and rel. hum.
            dht11.measure()
            temp = dht11.temperature()# temp in celcius
            hum = dht11.humidity()# rel humidity in %
            #encode data into utf-8 format (not entirely necessary, the dht library should handle this)
            temp_text = _encode_data(f"{temp}*C")
            hum_text = _encode_data(f"{hum}%")
            #package data and send it over bluetooth at specified addresses
            _dht11_TEMP.write(temp_text, send_update = True)
            _dht11_HUM.write(hum_text, send_update = True)
        #print error, typically a CPU crash error triggers this.    
        except OSError as e:
            print("DHT11 read error: ", e)
        #rest dht11 sensor to keep within duty cycle    
        await asyncio.sleep(2)


# Serially wait for connections. Don't advertise while a central is connected.
async def peripheral_task():
    while True:
        try:
            #advertise service
            async with await aioble.advertise(
                _ADV_INTERVAL_US, #broadcast frequency
                name = "AGSTATION", #broadcasted connection name
                services = [_AGSTA_SERVICE_UUID], #list services available at connection
            ) as connection:
                #print information of connected devices when they connect
                print("Connection from ", connection.device)
                #listens for a disconnection before continuing loop
                await connection.disconnected()
                
        except asyncio.CancelledError:
            # Catch the CancelledError
            print("Peripheral task cancelled")
            
        except Exception as e:
            print("Error in peripheral_task: ", e)
            
        finally:
            # Ensure the loop continues to the next iteration
            await asyncio.sleep_ms(100)

async def main():
    #continuously gathers tasks for a service
    await asyncio.gather(
        peripheral_task(),
        dht_read(),
    )

asyncio.run(main())