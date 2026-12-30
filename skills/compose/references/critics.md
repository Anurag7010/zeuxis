# The critics (together: Parrhasius, who fooled Zeuxis with a painted curtain)

Four agents with fresh eyes. They must not see build scripts, `scene.json`, the brief or your opinion: only pictures.

    critics.py PROJECT packet out/v3.png            work/critics/v3/: whole, thumb, grey, one crop per element with its photo beside it
    critics.py PROJECT ab out/v2.png out/v3.png     two sheets, the second with the sides swapped, and a private key

| Agent | Gets | Asks |
|---|---|---|
| `zeuxis:stranger` | thumb.png, then whole.png | what is it, what can you read, what do you not recognise |
| `zeuxis:inspector` | crops/*.png (left poster, right photo), at most eight at a time | what was lost, kept, recoloured, cut badly |
| `zeuxis:light-and-depth` | whole.png, grey.png, approved.png if there is one | does the light act, do things touch, is there depth |
| `zeuxis:art-director` | thumb.png, whole.png, the title crop | hierarchy, repetition, lettering, clutter |

Start all four in one message. Give the paths and "Review these", nothing else. No "I changed the hair", no "it should look like".

**Then you are the judge of the critics.**
1. Have each finding confirmed by a **new** inspector that gets only the picture and the claims: "Someone else made these claims. Some are wrong. Is the thing
   visible at that place, and is it a mistake of the poster?" Drop what it rejects. Then look at the rest at 100 % yourself
   (`critics.py PROJECT look out/v3.png x0,y0,x1,y1`).
2. Take the three that hurt most. Fix only those. Re-render, run `drift.py`, `finish.py check`, `typecheck.py`.
3. `ab`, and give the art director first one sheet, then in a **new** agent the swapped one. The same picture must win both times.
   A changed answer is a tie. Keep the fix only if it wins; a tie keeps the older version unless the fix removed a plain mistake.
4. At most four rounds. Then compare the last version with the approved comp in the same way. If the comp wins, go back and say so.

5. **Last question: is it good enough?** Checks and comparisons only prove it is clean, and that it beats its own last version. Send whole.png and
   thumb.png to two new art directors with "Would you post this?" Both must say `"post": true`. If not, take the biggest `lift`, build it (it is usually
   something missing, not something wrong), and ask two new ones. Still no after three tries: hand over, and call it "not ready to publish" with their reasons.

**When the user and the critics disagree, the user is right.** On El Clásico v3 art directors asked three times for a hot warm rim on the faces; the user called it too harsh
and approved the soft version. Give critics the user's settled decisions as "do not comment on", without the reasons. Two rounds are usually enough.

**What they can and cannot do.** On 29 known faults and 36 clean views: 93 % caught together with the scripts (`inspect_cut.py`, `finish.py`), 8 % false alarms after
the confirming look. Missed: a lamp that lights nothing, and a picture that is all one brown. So check those two yourself: `scene.py grey` and `tones.py`.
