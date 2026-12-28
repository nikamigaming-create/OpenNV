ALARM = True
import os
exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "robot_monitor.py"), encoding="utf-8").read(), "robot_monitor.py", "exec"))
