"""Small INT8 E5 model on one CPU thread, lazy loaded without any server."""
import hashlib
from pathlib import Path

import numpy as np

from .client import VERSION_ROOT


class LocalEmbedder:
    def __init__(self, cfg):
        self.cfg = cfg
        self.session = None
        self.tokenizer = None
        self.windows_processed = 0

    def _load(self):
        if self.session is not None:
            return
        import onnxruntime as ort
        from tokenizers import Tokenizer
        root = VERSION_ROOT / self.cfg['embedding_model_dir']
        for name, expected in self.cfg['embedding_files_sha256'].items():
            path = root / name
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f'Local embedding file missing or checksum mismatch: {name}')
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(root / 'model.onnx'), sess_options=options,
                                            providers=['CPUExecutionProvider'])
        self.tokenizer = Tokenizer.from_file(str(root / 'tokenizer.json'))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()

    def embeddings(self, model, texts):
        if model != self.cfg['embedding_model'] or not texts:
            raise ValueError('Local embedding model mismatch or empty input.')
        self._load()
        data = []
        for i, text in enumerate(texts):
            role = 'query: ' if text.startswith('query: ') else 'passage: '
            body = text[len(role):] if text.startswith(role) else text
            ids = self.tokenizer.encode(body, add_special_tokens=False).ids
            prefix = self.tokenizer.encode(role, add_special_tokens=False).ids
            capacity = self.cfg['embedding_max_tokens'] - len(prefix) - 2
            overlap = self.cfg['embedding_overlap_tokens']
            if capacity <= overlap or overlap < 0 or self.cfg['embedding_max_tokens'] > 512:
                raise ValueError('Invalid local embedding window settings.')
            windows = []
            token_count = 0
            # Token windows cover the whole chunk; never silently truncate a PDF table.
            for start in range(0, max(1, len(ids)), capacity - overlap):
                window = [0] + prefix + ids[start:start + capacity] + [2]  # XLM-R <s>, </s>
                inputs = {'input_ids': np.asarray([window], dtype=np.int64),
                          'attention_mask': np.ones((1, len(window)), dtype=np.int64),
                          'token_type_ids': np.zeros((1, len(window)), dtype=np.int64)}
                inputs = {v.name: inputs[v.name] for v in self.session.get_inputs()}
                result = self.session.run(None, inputs)[0]
                vector = result[0].mean(axis=0) if result.ndim == 3 else result[0]
                norm = np.linalg.norm(vector)
                if not np.isfinite(norm) or norm == 0:
                    raise ValueError('Local model produced an invalid vector.')
                windows.append(vector / norm)
                token_count += len(window)
                self.windows_processed += 1
                if start + capacity >= len(ids):
                    break
            vector = np.mean(windows, axis=0)
            vector /= np.linalg.norm(vector)
            data.append({'index': i, 'embedding': vector.tolist(),
                         'usage': {'prompt_tokens': token_count, 'windows': len(windows)}})
        return {'model': self.cfg['embedding_model_revision'], 'data': data}
