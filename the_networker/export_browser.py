"""Run the selected Firefox profile in place, with session-only download routing."""
import configparser
import fcntl
from pathlib import Path
import subprocess
import time

ROOT=Path.home()/'Library'/'Application Support'/'Firefox'


def profiles(root=ROOT):
    config=configparser.RawConfigParser()
    config.read(root/'installs.ini')
    found=[root/config[s]['Default'] for s in config.sections() if 'Default' in config[s]]
    found+=sorted((root/'Profiles').glob('*'))
    return list(dict.fromkeys(p for p in found if (p/'prefs.js').is_file()))


def busy(profile):
    lock=profile/'.parentlock'
    if not lock.exists():
        return False
    with lock.open('r+') as f:
        try:
            fcntl.lockf(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def choose(home):
    choices=profiles()
    if not choices:
        raise RuntimeError('Open Firefox once and sign in, then retry.')
    saved=home/'selected-profile'
    default=saved.read_text().strip() if saved.exists() else choices[0].name
    selected=next((i for i,p in enumerate(choices,1) if p.name==default),1)
    print('Choose the Firefox profile where you are signed in:')
    for i,path in enumerate(choices,1):
        print(f'  {i}. {path.name}'+(' (open)' if busy(path) else ''))
    value=input(f'Profile number [Return for {selected}]: ').strip() or str(selected)
    if not value.isdecimal() or not 1<=int(value)<=len(choices):
        raise RuntimeError('Invalid profile number.')
    profile=choices[int(value)-1]
    while busy(profile):
        input('This profile is open. Quit Firefox with Command-Q, then press Return here. ')
    saved.write_text(profile.name)
    return profile


def start(profile,folder=None,headless=False):
    from selenium import webdriver
    from selenium.webdriver.firefox.service import Service
    if busy(profile):
        raise RuntimeError('The selected profile is already in use.')
    port_file=profile/'MarionetteActivePort'
    old=port_file.stat().st_mtime_ns if port_file.exists() else None
    # Firefox owns its profile. Do not hand it to geckodriver for preference changes.
    args=['/Applications/Firefox.app/Contents/MacOS/firefox','-no-remote','-profile',str(profile),
          '--marionette','--remote-debugging-port','0','about:blank']
    if headless:
        args.insert(1,'-headless')
    proc=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    driver=None
    try:
        for _ in range(200):
            if proc.poll() is not None:
                raise RuntimeError('Firefox exited. Quit other Firefox windows and retry.')
            if port_file.exists() and port_file.stat().st_mtime_ns!=old:
                port=port_file.read_text().strip()
                if port.isdecimal():
                    break
            time.sleep(.15)
        else:
            raise RuntimeError('Firefox automation did not start. Close other exports and retry.')
        options=webdriver.FirefoxOptions()
        options.enable_bidi=True
        driver=webdriver.Firefox(options=options,service=Service(
            service_args=['--connect-existing','--marionette-port',port]))
        if Path(driver.capabilities['moz:profile']).resolve()!=profile.resolve():
            raise RuntimeError('Firefox opened a different profile.')
        driver.switch_to.new_window('tab')
        if folder:
            driver.browser.set_download_behavior(True,str(folder))
        return driver,proc
    except BaseException:
        stop(driver,proc)
        raise


def stop(driver,proc):
    try:
        if driver:
            driver.quit()
    finally:
        if proc.poll() is None:
            subprocess.run(["/usr/bin/swift","-e",
                "import AppKit; if let app=NSRunningApplication(processIdentifier:"+str(proc.pid)+"),"
                "app.bundleIdentifier==\"org.mozilla.firefox\" { app.terminate() }"])
        # Firefox still needs time to flush the profile after WebDriver disconnects.
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            print('Please quit the export Firefox window with Command-Q.')
