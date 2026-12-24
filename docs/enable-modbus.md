# Enable Modbus on the IGLU pump

The integration needs the pump's Modbus TCP server. Only one Modbus client may be connected at a time, so close other Modbus tools before you add the integration.

## 1. Log in to the pump's web UI

Open the pump's web UI in a browser (use the pump's IP address on your network), choose the user type **User** and enter the password. The factory default password for the *User* account is `iglutech`. It may be changed by your installer or in a later firmware, so check with IGLU if it does not work.

![Log in](images/enable-modbus-01.png)

## 2. Open the Modbus server settings

In the left menu choose the heat pump (drop) icon, then **Modbus server**.

![HeatPump menu](images/enable-modbus-02.png)

## 3. Enable the server

On the **Modbus server** tab set *mode* to **TCP**, tick **Enable server** and press **Set**. *Status* shows *Disconnected* until a client connects.

![Modbus server](images/enable-modbus-03.png)

## 4. Check port and id

On the **TCP Settings** tab you find the **port** (default 11502) and the **id** (default 3). You need both when you add the integration in Home Assistant; they must match exactly.

![TCP settings](images/enable-modbus-04.png)

## Check the connection from a Windows PC

PowerShell:

```
Test-NetConnection <pump-ip> -Port 11502
```

`TcpTestSucceeded : True` means the server accepts connections.
