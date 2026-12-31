def edit(n,rows):
    s=open(n,encoding='utf-8').read()
    for a,b in rows:
        assert s.count(a)==1,(n,s.count(a),a[:80]); s=s.replace(a,b)
    open(n,'w',encoding='utf-8',newline='\n').write(s)
edit('jacket_cloth.py',[("(t > .22)) & (t < LONG)","((t > .22) & (np.abs(v[:, 0]) > .30))) & (t < LONG)")])
edit('suit_altar.py',[
 ("HANGS = np.array([0, .16, 2.52])","HANGS = np.array([0, .16, 2.40])"),("BOW = np.array([0, .16, 3.02])","BOW = np.array([0, .16, 2.86])"),
 ("srgb('2a64b4'), srgb('1b468a')","srgb('3a69bd'), srgb('24509c')"),
 ('''            out.append(hewn((x + wide / 2, front + deep / 2 + r.uniform(-.018, .018), (low + high) / 2 + r.uniform(-.006, .006)), (wide / 2 - .004, deep / 2, (high - low) / 2 - .002), seed, 900, stone, .016))
            x += wide
''','''            top = high - .045
            out.append(hewn((x + wide / 2, front + deep / 2 + r.uniform(-.010, .010), (low + top) / 2), (wide / 2 - .003, deep / 2, (top - low) / 2), seed, 800, stone, .016, .7))
            x += wide
        # Long flat treads lie on every course and stand out over it a little.
        x = -half - .03
        while x < half:
            wide = min(r.uniform(.75, 1.25), half + .03 - x)
            if half + .03 - x - wide < .3: wide = half + .03 - x
            seed += 1
            out.append(hewn((x + wide / 2, front + deep / 2 - .045 + r.uniform(-.008, .008), high - .022 + r.uniform(-.003, .003)), (wide / 2 - .002, deep / 2 + .01, .023), seed, 700, tread, .010, .45))
            x += wide
'''),
 ("out, stone = [], STONE()\n    seed = 0","out, stone, tread = [], STONE(), PALE()\n    seed = 0"),
 ("tall = r.uniform(.19, .43)","tall = r.uniform(.25, .52)"),("root = r.uniform(.030, .050)","root = r.uniform(.027, .045)"),
 ("top = top[np.argmax(top[:, 2] + s * top[:, 0] * .6)]","top = top[np.argmax(s * top[:, 0] + top[:, 2] * .35)]"),
 ("        out.append(tube(top + np.stack([.016 * np.cos(np.linspace(0, 6.3, 12)), .016 * np.sin(np.linspace(0, 6.3, 12)), 0 * np.linspace(0, 1, 12)], 1), .0075, 6, cord))\n","        out.append(lathe([(.001, -.017), (.013, -.011), (.016, 0), (.012, .012), (.001, .016)], 9, cord, .2, seed=s + 3).move(top))\n"),
 ("        far = (rest - np.array([s * .68, 0, -.40])) * [1, 1, 1]\n        tip = v[(np.sign(rest[:, 0]) == s) & (length(far) < .11)].mean(0)\n",""),
 ("        ([(2.9, -1.0, 5.2), (2.72, -1.0, 3.7), (2.95, -1.1, 2.3), (2.75, -1.2, 1.0), (2.85, -1.4, 0)], .060)))]","    ))]"),
 ("far = 3.7 - .9 * step(1.2, 3.4, y)","far = 4.7 - 1.5 * step(1.4, 3.4, y)"),("3.4 * np.sin(g) + .1], 2)","4.9 * np.sin(g) + .1], 2)"),
 ("np.linspace(-4.6, 4.6, n)","np.linspace(-5.4, 5.4, n)"),
 ("small={'orm': size // 2}","small={'orm': 1024, 'normal': 2048}"),("[suit] + made, 86)","[suit] + made, 80)")])
