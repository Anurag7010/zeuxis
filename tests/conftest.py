"""Three tests measure version 1's pictures, which hold photos that may not be shared. Without them, those tests are left out."""
import os
HERE = os.path.dirname(__file__)
if not (os.path.isdir(HERE + "/known_faults") and os.path.isdir(os.path.expanduser("~/Desktop/photo-manip/edit-1"))): collect_ignore = ["test_drift.py", "test_measure.py", "test_type.py"]
