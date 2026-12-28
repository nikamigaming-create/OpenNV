"""The window that asks a player for the folders and shows how far the build is."""
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog,messagebox,scrolledtext,ttk
from . import owned
from .worlds import ROOT
from ..names import MAKER,ROAD

TITLE=MAKER+' - Old Worlds Builder'
FOLDERS=(('fallout1','Fallout folder'),('fallout2','Fallout 2 folder'),('new_vegas','New Vegas folder'),('opennv','OpenNV folder'),
         ('long_haul',ROAD+' folder (optional)'),('output','Put the finished mods in'))
BUTTON=len(FOLDERS)                                 # the rows below the folders
LOG=BUTTON+1

def guessed():
    """What the shops on this PC already know."""
    out={}
    for key,campaign in (('fallout1','fallout-1'),('fallout2','fallout-2')):
        try:out[key]=str(owned.home(campaign))
        except FileNotFoundError:pass
    found=owned.shop('Fallout New Vegas','Fallout New Vegas enplczru')
    if found:out['new_vegas']=str(found)
    return out

class Window:
    def __init__(self):
        self.root=tk.Tk();self.root.title(TITLE);self.root.columnconfigure(1,weight=1);self.root.rowconfigure(LOG,weight=1)
        self.said={key:tk.StringVar(value=value) for key,value in guessed().items()}
        self.lines=queue.Queue();self.job=None
        for n,(key,title) in enumerate(FOLDERS):self.field(n,key,title)
        self.start=ttk.Button(self.root,text='Build both worlds',command=self.begin);self.start.grid(row=BUTTON,column=1,sticky='e',pady=6)
        self.log=scrolledtext.ScrolledText(self.root,height=18,width=110,state='disabled');self.log.grid(row=LOG,column=0,columnspan=3,sticky='nsew',padx=8,pady=8)
        self.root.protocol('WM_DELETE_WINDOW',self.close);self.root.after(100,self.read)
    def field(self,row,key,title):
        value=self.said.setdefault(key,tk.StringVar())
        choose=lambda:value.set(filedialog.askdirectory(title=title,initialdir=value.get() or None) or value.get())
        parts=(ttk.Label(self.root,text=title),ttk.Entry(self.root,textvariable=value),ttk.Button(self.root,text='Choose...',command=choose))
        for column,part in enumerate(parts):part.grid(row=row,column=column,sticky='ew',padx=8,pady=2)
    def order(self):
        words=[]
        for key,value in self.said.items():
            if value.get().strip():words+=['--'+key.replace('_','-'),value.get().strip()]
        return words
    def begin(self):
        if not self.said['output'].get().strip():return messagebox.showinfo(TITLE,'Choose where the finished mods should go.')
        self.start['state']='disabled'
        self.job=subprocess.Popen([sys.executable,'-u','-m','wastes.classic.worlds',*self.order()],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace')
        threading.Thread(target=self.listen,args=(self.job,),daemon=True).start()
    def listen(self,job):
        for line in job.stdout:self.lines.put(line)
        self.lines.put(None if job.wait() else '\nThe worlds are ready.\n')
        self.lines.put(False)
    def read(self):
        """Show what came in since the last look."""
        while not self.lines.empty():
            line=self.lines.get()
            if line is False:self.start['state']='normal'
            elif line:
                self.log['state']='normal';self.log.insert('end',line);self.log.see('end');self.log['state']='disabled'
        self.root.after(100,self.read)
    def close(self):
        if self.job and self.job.poll() is None:
            if not messagebox.askyesno(TITLE,'Stop the build? Finished maps are kept.'):return
            subprocess.run(['taskkill','/T','/F','/PID',str(self.job.pid)],capture_output=True)
        self.root.destroy()

def ask():
    Window().root.mainloop()
    return 0
