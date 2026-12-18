"""Lazy, offline Orekit runtime. Importing this module does not start Java."""
from __future__ import annotations

import hashlib
import importlib.metadata as metadata
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Lock

DATA = Path(__file__).with_name('data')
PACKAGES = ('orekit-jpype', 'JPype1', 'jdk4py', 'numpy')
_LOCK = Lock()


def runtime_identity():
    """Safe for web fingerprints: no JVM, no downloads, no hidden fallback."""
    versions = {}
    for name in PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = 'missing'
    archive, manifest = DATA/'orekit-data.zip', DATA/'orekit-data.manifest.json'
    try:
        jars = metadata.distribution('orekit-jpype').locate_file('orekit_jpype/jars')
        orekit_version = next(jars.glob('orekit-*.jar')).stem.removeprefix('orekit-')
    except (metadata.PackageNotFoundError, StopIteration):
        orekit_version = 'missing'
    return dict(engine='Orekit', packages=versions,
                orekit_version=orekit_version,
                data_sha256=hashlib.sha256(archive.read_bytes()).hexdigest() if archive.exists() else 'missing',
                manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.exists() else 'missing',
                inertial_frame='GCRF', terrestrial_frame='ITRF/IERS_2010/simpleEOP',
                ground_shape='WGS84', isl_obstruction_radius_km=6371.0,
                contact_model='fixed UTC samples; unchanged interval semantics')


def _windows_native_path():
    """Work around JPype #1380 without moving the project or patching packages.

    Java System.load mishandles non-ASCII native-module paths on Windows. Cache
    ONLY the installed native extension in a writable ASCII temp directory and
    verify its bytes before importing. The cache is reused, not copied per run.
    """
    if os.name != 'nt':
        return
    spec = importlib.util.find_spec('_jpype')
    if spec is None:
        raise RuntimeError('JPype is missing. Install requirements.txt in the SatVAL environment.')
    source = Path(spec.origin)
    if str(source).isascii():
        return
    if '_jpype' in sys.modules:
        raise RuntimeError('Start the Orekit adapter before other JPype users in this process (Windows Unicode path).')
    content = source.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    key = hashlib.sha256((str(source) + digest).encode()).hexdigest()[:24]
    candidates = [os.environ.get('SATVAL_JAVA_CACHE'), tempfile.gettempdir(),
                  str(Path(os.environ.get('SYSTEMROOT', 'C:/Windows'))/'Temp'), 'C:/Temp']
    for candidate in candidates:
        if not candidate or not candidate.isascii():
            continue
        try:
            directory = Path(candidate)/('satval-jpype-' + key)
            directory.mkdir(parents=True, exist_ok=True)
            target = directory/source.name
            if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
                    stream.write(content)
                    temporary = Path(stream.name)
                temporary.replace(target)
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise RuntimeError('JPype native cache checksum mismatch')
            native_spec = importlib.util.spec_from_file_location('_jpype', target)
            module = importlib.util.module_from_spec(native_spec)
            native_spec.loader.exec_module(module)
            sys.modules['_jpype'] = module
            return directory
        except OSError:
            continue
    raise RuntimeError('JPype needs a writable ASCII temporary path on Windows. '
                       'Set SATVAL_JAVA_CACHE to such a directory; the project can keep its Korean path.')


def start_jvm():
    with _LOCK:
        if 'jpype' in sys.modules and sys.modules['jpype'].isJVMStarted():
            return sys.modules['jpype'].JClass
        native_cache = _windows_native_path()
        try:
            import jpype
            import jdk4py
            java_home = Path(jdk4py.JAVA_HOME)
            relative = 'bin/server/jvm.dll' if os.name == 'nt' else 'lib/server/libjvm.dylib' if sys.platform == 'darwin' else 'lib/server/libjvm.so'
            jars = metadata.distribution('orekit-jpype').locate_file('orekit_jpype/jars')
            # Explicit JClass loading avoids the JPype package scanner's need
            # for jdk.zipfs, which the small jdk4py runtime does not include.
            previous_tmpdir = os.environ.get('TMPDIR')
            try:
                if native_cache:
                    os.environ['TMPDIR'] = str(native_cache)
                jpype.startJVM('--enable-native-access=ALL-UNNAMED', jvmpath=str(java_home/relative),
                               classpath=[str(jars/'*')], convertStrings=True)
            finally:
                if previous_tmpdir is None:
                    os.environ.pop('TMPDIR', None)
                else:
                    os.environ['TMPDIR'] = previous_tmpdir
            return jpype.JClass
        except (ImportError, metadata.PackageNotFoundError) as exc:
            raise RuntimeError('Orekit dependencies are missing. Install requirements.txt in the SatVAL environment.') from exc


def validated_data():
    try:
        manifest = json.loads((DATA/'orekit-data.manifest.json').read_text(encoding='utf-8'))
        archive = DATA/'orekit-data.zip'
        if hashlib.sha256(archive.read_bytes()).hexdigest() != manifest['archive_sha256']:
            raise ValueError('checksum mismatch')
        return archive, manifest
    except (OSError, ValueError, KeyError) as exc:
        raise ValueError('Orekit data is missing or invalid. Restore the pinned data archive and manifest; no zero-EOP fallback is used.') from exc
