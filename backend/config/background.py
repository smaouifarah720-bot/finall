from concurrent.futures import ThreadPoolExecutor


executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="noria-background")
