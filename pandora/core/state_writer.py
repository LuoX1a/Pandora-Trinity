"""Persist an immutable GUI snapshot without doing file I/O on the Qt thread."""
import json
from pathlib import Path
import shutil
import tempfile

import numpy as np


def write_state(path, backup, metadata, arrays):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='pandora_state_', suffix='.tmp', delete=False) as handle:
            temporary = Path(handle.name)
            np.savez_compressed(handle, metadata=np.array(json.dumps(metadata, ensure_ascii=False)), **arrays)
        with np.load(temporary, allow_pickle=False) as archive:
            check = json.loads(str(archive['metadata'].item()))
            if check['state_version'] != metadata['state_version']:
                raise ValueError('Versión de estado inválida')
        if path.is_file():
            try:
                shutil.copyfile(path, backup)
            except OSError:
                pass
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
