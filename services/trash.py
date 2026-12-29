"""Enviar archivos y carpetas a la Papelera del sistema. Si no se puede, se quedan donde están."""

import os
import sys


class TrashError(Exception):
    """No se pudo enviar a la Papelera; el archivo no se ha borrado."""


def _folder_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            full = os.path.join(root, name)
            if len(full) >= 260:
                raise TrashError('No se envió a la Papelera: dentro hay rutas demasiado largas para Windows. La carpeta sigue en su sitio.')
            total += os.path.getsize(full)
    return total


def _windows_trash_problem(path):
    """
    Windows borra para siempre, sin avisar, lo que no cabe en la Papelera o está en una unidad que no tiene
    (red, memorias USB). Se comprueba antes, porque después ya no hay remedio.
    """
    import ctypes
    import winreg

    kernel32 = ctypes.windll.kernel32
    mount = ctypes.create_unicode_buffer(1024)
    if not kernel32.GetVolumePathNameW(ctypes.c_wchar_p(path), mount, len(mount)):
        return 'no se pudo identificar la unidad'
    if kernel32.GetDriveTypeW(ctypes.c_wchar_p(mount.value)) != 3:  # DRIVE_FIXED
        return 'esa unidad no tiene Papelera (es de red o extraíble)'
    volume = ctypes.create_unicode_buffer(128)
    if not kernel32.GetVolumeNameForVolumeMountPointW(ctypes.c_wchar_p(mount.value), volume, len(volume)):
        return 'no se pudo identificar la unidad'
    guid = volume.value[volume.value.find('{'):volume.value.find('}') + 1]
    base = r'Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket'
    settings = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base + '\\Volume\\' + guid) as key:
            for name in ('NukeOnDelete', 'MaxCapacity'):
                try:
                    settings[name] = int(winreg.QueryValueEx(key, name)[0])
                except (OSError, TypeError, ValueError):
                    pass
    except OSError:
        pass  # Sin ajustes propios: Windows usa la Papelera con su tamaño normal
    if settings.get('NukeOnDelete'):
        return 'la Papelera está desactivada en esa unidad'
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, r'Software\Microsoft\Windows\CurrentVersion\Policies\Explorer') as key:
                if winreg.QueryValueEx(key, 'NoRecycleFiles')[0]:
                    return 'la Papelera está desactivada en este equipo'
        except OSError:
            pass
    capacity = settings.get('MaxCapacity')
    size = _folder_size(path) if os.path.isdir(path) else os.path.getsize(path)
    if capacity is not None and size >= capacity * 1024 * 1024:
        return 'no cabe en la Papelera'
    return None


def move_to_trash(path):
    """Envía un archivo o carpeta a la Papelera o lanza TrashError. Nunca borra de forma definitiva."""
    path = os.path.abspath(str(path))
    try:
        if sys.platform == 'win32':
            problem = _windows_trash_problem(path)
            if problem:
                raise TrashError(f'No se envió a la Papelera: {problem}. Sigue en su sitio.')
        from send2trash import send2trash
        send2trash(path)
    except TrashError:
        raise
    except Exception as exc:
        raise TrashError(f'No se pudo enviar a la Papelera: {str(exc).rstrip(".")}. No se borró.') from exc
    if os.path.lexists(path):
        raise TrashError('El sistema no lo movió a la Papelera. Sigue en su sitio.')
