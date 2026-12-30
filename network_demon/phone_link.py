"""Opt-in, foreground Tailscale Serve on a separate loopback listener."""
import json
import re
import shutil
import subprocess
import threading
import time
from http.server import ThreadingHTTPServer


def config(*args):
    if not shutil.which('tailscale'):
        raise ValueError('Install Tailscale on the Mac and phone, then connect both.')
    proc=subprocess.run(['tailscale',*args,'--json'],capture_output=True,timeout=8)
    if proc.returncode:
        raise ValueError('Open Tailscale on the Mac and sign in.')
    return json.loads(proc.stdout)


class PhoneLink:
    def __init__(self):
        self.child=None
        self.listener=None
        self.url=None
        self.usb=None

    def stop(self):
        if self.usb:
            try:
                subprocess.run([*self.usb,'reverse','--remove','tcp:18769'],
                               capture_output=True,timeout=5)
            except (OSError,subprocess.TimeoutExpired):
                pass
            self.usb=None
        if self.listener:
            self.listener.shutdown()
            self.listener.server_close()
            self.listener=None
        if self.child and self.child.poll() is None:
            self.child.terminate()
            try:
                self.child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
        self.child=self.url=None

    def start(self,desktop):
        if self.child and self.child.poll() is None:
            return
        self.stop()
        status=config('status')
        if status.get('BackendState')!='Running':
            raise ValueError('Connect Tailscale on this Mac and phone. Then select Enable phone again.')
        host=status['Self']['DNSName'].rstrip('.')
        if not re.fullmatch(r'[a-zA-Z0-9.-]+\.ts\.net',host):
            raise ValueError('Enable MagicDNS and HTTPS in Tailscale first.')
        if '9443' in json.dumps(config('serve','status')):
            raise ValueError('Tailscale port 9443 is in use. Existing services were left alone.')
        server=self.listen(desktop,host+':9443','https')
        try:
            self.child=subprocess.Popen(['tailscale','serve','--https=9443',
                f'http://127.0.0.1:{server.server_port}'],stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            for _ in range(10):
                time.sleep(.35)
                if self.child.poll() is not None:
                    break
                routes=json.dumps(config('serve','status'))
                if '9443' in routes and '127.0.0.1:'+str(server.server_port) in routes:
                    self.url=server.origin+server.prefix
                    return
            raise ValueError('Tailscale Serve did not start. Check HTTPS and Serve permissions in Tailscale.')
        except Exception:
            self.stop()
            raise

    def listen(self,desktop,address,scheme):
        server=ThreadingHTTPServer(('127.0.0.1',0),desktop.RequestHandlerClass)
        server.address=address
        server.origin=scheme+'://'+address
        server.desktop=False
        if hasattr(desktop,'planner'):
            server.planner=desktop.planner
        server.prefix=desktop.phone_prefix
        server.db,server.lock,server.policy=desktop.db,desktop.lock,desktop.policy
        server.sessions,server.trial=desktop.sessions.copy(),desktop.trial
        server.sessions.clear()
        self.listener=server
        threading.Thread(target=server.serve_forever,daemon=True).start()
        return server

    def android(self,desktop):
        adb=shutil.which('adb')
        if not adb:
            raise ValueError('Android platform tools are missing on this Mac.')
        self.stop()
        command=[adb,'-d']
        server=self.listen(desktop,'127.0.0.1:18769','http')
        try:
            subprocess.run([*command,'reverse','--no-rebind','tcp:18769',f'tcp:{server.server_port}'],
                           check=True,capture_output=True,timeout=8)
            self.usb=command
            self.url=server.origin+server.prefix
            subprocess.run([*command,'shell','am','start','-a','android.intent.action.VIEW',
                            '-d',self.url,'-p','com.android.chrome'],check=True,capture_output=True,timeout=10)
        except (OSError,subprocess.SubprocessError):
            self.stop()
            raise ValueError('Connect one authorised Android phone over USB with Chrome installed. Check that port 18769 is free.') from None
