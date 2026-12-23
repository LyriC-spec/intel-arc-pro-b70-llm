"""Use with worker.py. For the start command, pass cpu_layers=0 or 8, no MTP."""
import json, os, sys
import worker

worker.MODEL = os.getenv('MODEL','/models/Ornith-1.5-35B-Q5_K_M.gguf')
worker.OPTIONS[worker.OPTIONS.index('--ctx-size') + 1]='32768'
base = worker.OPTIONS[:]

if __name__ == '__main__':
    try:
        for line in sys.stdin:
            command=json.loads(line)
            if command['op']=='start':
                layers=command.pop('cpu_layers')
                if layers not in (0,8) or command['mtp']:
                    raise ValueError('Expected 0 or 8 CPU MoE layers, MTP off')
                worker.OPTIONS=base+(['--n-cpu-moe',str(layers)] if layers else [])
            print(json.dumps(worker.perform(command)),flush=True)
    finally:
        worker.stop()
