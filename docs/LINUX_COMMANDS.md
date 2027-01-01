# Linux study: terminal commands

These commands belong to the Linux study (KVM and Docker Engine) of Sayed Bin Fahad, <https://github.com/Fa-had/vm-vs-docker>. They were in the README before. They do not work on Windows; for Windows see the [README](../README.md).

Run these commands from your Debian host terminal.

## 1. Start KVM virtual machine

```bash
sudo virsh -c qemu:///system start benchmark-vm
```

## 2. Start Docker container

```bash
sudo docker start benchmark-container
```

## 3. Check both are running

```bash
sudo virsh -c qemu:///system list --all
sudo docker ps
```

## 4. Open both websites

**KVM:**

```bash
xdg-open http://192.168.122.245/
```

**Docker:**

```bash
xdg-open http://127.0.0.1:8080/
```

If the VM website does not open, check its current IP address and use that address instead:

```bash
sudo virsh -c qemu:///system domifaddr benchmark-vm --source lease
```

## 5. Stop both after demonstration

```bash
sudo virsh -c qemu:///system shutdown benchmark-vm
sudo docker stop benchmark-container
```

No rebuilding or reinstalling is required.

## Nginx setup in the VM

These lines had lost their spaces in the old README. The spaces were put back and a stray quote was removed; the commands were not run again. `index.html` and `nginx.conf` must already be in `/tmp` of the VM.

```bash
ssh -i ~/.ssh/vm_benchmark ubuntu@"$VM_IP"
sudo cp /etc/nginx/nginx.conf /etc/nginx/nginx.conf.original
sudo install -m 644 /tmp/index.html /var/www/html/index.html
sudo install -m 644 /tmp/nginx.conf /etc/nginx/nginx.conf
sudo nginx -t && sudo systemctl restart nginx
```
