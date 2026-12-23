"""Convert replay.py output to CSV, including optional host-side sensor readings."""
import csv, json, sys

columns = """test pair port start_utc h2d d2h start_s prompt_n prompt_ms
predicted_n predicted_ms cache_n draft_n draft_n_accepted ttft_s wall_s
returned_ids input_hash output_hash temp_start gpu_max vram_max mhz
energy_j monitored_s aer_delta""".split()
if __name__=='__main__':
    writer=csv.DictWriter(sys.stdout,columns,lineterminator='\n')
    writer.writeheader()
    for line in sys.stdin:
        rows=json.loads(line)
        if len(rows)!=2:
            raise ValueError('Expected pairs')
        writer.writerows(rows)
