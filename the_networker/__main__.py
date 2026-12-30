"""Local, voice and text review console."""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from . import store, previews, images, watch, lookup, graph, conversation, intake, telegram, inbox, mobile, importer, contact_rules, enrichment, identity as identities
from .intent import infer
from .voice import transcribe, record

VIEWS = {
    "inbox": """SELECT id,message,kind,state,datetime(sent,'unixepoch') AS sent,reply,
                       note,image,digest,error FROM tg_inbox ORDER BY id""",
    "images": "SELECT * FROM images",
    "paused": """SELECT t.id,n.contact,c.name,n.body,(SELECT max(id) FROM notes) AS through_note
                 FROM tasks t JOIN notes n ON n.id=t.note JOIN active_contacts c ON c.id=n.contact
                 WHERE t.kind='draft' AND t.state='paused' ORDER BY t.id""",
    "holds": "SELECT outreach_holds.*,body FROM outreach_holds JOIN notes ON notes.id=outreach_holds.note",
    "queue": """SELECT notes.*,reviews.data FROM notes JOIN reviews ON reviews.note=notes.id
                WHERE reviews.state='pending' ORDER BY notes.id""",
    "contacts": "SELECT * FROM active_contacts",
    "notes": """SELECT notes.*, reviews.state, reviews.data FROM notes
                LEFT JOIN reviews ON notes.id=reviews.note ORDER BY notes.id DESC""",
    "tasks": """SELECT tasks.*, notes.contact, notes.body, reviews.data FROM tasks
                JOIN notes ON tasks.note=notes.id JOIN reviews ON reviews.note=tasks.note""",
}


def speech(args):
    if not args.whisper_model:
        args.whisper_model = (intake.TURBO if getattr(args, 'staged', False) and intake.TURBO.is_file()
                              else intake.CACHE / 'whisper-models/ggml-base.bin')
    if args.record is not None:
        print(f"Recording requested for {args.record} seconds on input {args.device}", file=sys.stderr, flush=True)
        body = record(args.record, args.whisper_model, args.device)
    elif args.audio:
        body = transcribe(args.audio, args.whisper_model)
    else:
        return None
    print("Transcript · " + json.dumps(body, ensure_ascii=False), file=sys.stderr)
    return body


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path.home()/".the-networker"/"notes.sqlite3")
    parser.add_argument("--port", type=int, default=8080)
    commands = parser.add_subparsers(dest="command", required=True)
    note = commands.add_parser("note", help="Read one note from stdin")
    ask = commands.add_parser("ask", help="Ask about people or connections")
    ask.add_argument("--capabilities", action="store_true", help="List model requirements and examples")
    ask.add_argument("--explain", action="store_true", help="Show retrieval method and actual model use")
    routing = ask.add_mutually_exclusive_group()
    routing.add_argument("--semantic", action="store_true", help="Require local encoder if escalation is needed")
    routing.add_argument("--literal",action="store_true",help="Never use MiniLM for search")
    ask.add_argument("words", nargs="*")
    for action in (ask, note):
        source = action.add_mutually_exclusive_group()
        source.add_argument("--audio", type=Path)
        source.add_argument("--record", type=int, metavar="SECONDS")
        action.add_argument("--device", type=int, default=0)
        action.add_argument("--whisper-model", type=Path)
    identity = note.add_mutually_exclusive_group()
    identity.add_argument("--contact", type=int)
    identity.add_argument("--person", help="Exact name of one existing contact")
    note.add_argument("--staged", action="store_true", help="Use short-lived local workers")
    note.add_argument("--image", action="append", default=[], type=Path)
    note.add_argument("--projector", type=Path, help="Qwen vision projector for attached PNG/JPEG/HEIC")
    note.add_argument("--offline", action="store_true", help="Capture without inference")
    for cmd in ("interpret", "reject", "profile", "brief", "done"):
        commands.add_parser(cmd).add_argument("id", type=int)
    accept = commands.add_parser("accept")
    accept.add_argument("id", type=int)
    choose = accept.add_mutually_exclusive_group()
    choose.add_argument("--contact", type=int)
    choose.add_argument("--new", action="store_true")
    commands.add_parser("duplicates")
    merge = commands.add_parser("merge")
    merge.add_argument("keep", type=int)
    merge.add_argument("duplicate", type=int)
    merge.add_argument("--confirm-same-person", required=True, action="store_true")
    correct = commands.add_parser("correct")
    correct.add_argument("note", type=int)
    correct.add_argument("kind")
    correct.add_argument("old")
    edit = correct.add_mutually_exclusive_group(required=True)
    edit.add_argument("--to")
    edit.add_argument("--remove", action="store_true")
    resume = commands.add_parser("resume-draft", help="Resume one paused local draft after review")
    resume.add_argument("id", type=int)
    resume.add_argument("--through-note", type=int, required=True)
    resume.add_argument("--confirm-no-opt-out", action="store_true", required=True)
    commands.add_parser("discard-draft").add_argument("id", type=int)
    block = commands.add_parser("resolve-stop", help="Apply a held note as an opt-out only")
    block.add_argument("id", type=int)
    block.add_argument("--contact", type=int, required=True)
    dismiss = commands.add_parser("dismiss-hold", help="Discard an offline or rejected note after checking for opt-outs")
    dismiss.add_argument("id", type=int)
    dismiss.add_argument("--confirm-no-opt-out", action="store_true", required=True)
    commands.add_parser("due")
    commands.add_parser("introductions")
    commands.add_parser("reconnect").add_argument("--days", type=int, default=90)
    for cmd in VIEWS:
        commands.add_parser(cmd)
    commands.add_parser("search").add_argument("words", nargs="+")
    preview = commands.add_parser("preview")
    preview.add_argument("task", type=int)
    preview.add_argument("channel", choices=["gmail", "calendar", "linkedin"])
    preview.add_argument("recipient")
    for field in ("start", "end", "location"):
        preview.add_argument("--" + field)
    decision = commands.add_parser("preview-decision")
    decision.add_argument("id", type=int)
    decision.add_argument("decision", choices=["simulate", "uncertain", "reply", "cancel"])
    commands.add_parser("image").add_argument("path", type=Path)
    attach = commands.add_parser("attach-image")
    attach.add_argument("id", type=int)
    attach.add_argument("--contact", type=int, required=True)
    attach.add_argument("--name", required=True)
    commands.add_parser("reject-image").add_argument("id", type=int)
    watcher = commands.add_parser("watch")
    watcher.add_argument("--days", type=int, default=90)
    watcher.add_argument("--once", action="store_true")
    for action in ("dismiss-reminder", "cancel-reminder"):
        commands.add_parser(action).add_argument("id", type=int)
    for cmd, help_text in (("person", "Show a person's history by name or ID"),
                           ("who", "Find people by work, help or interests")):
        query = commands.add_parser(cmd, help=help_text)
        query.add_argument("terms", nargs="+")
        query.add_argument("--json", action="store_true")
    commands.add_parser("introduce").add_argument("target", nargs="+")
    network = commands.add_parser("graph")
    network.add_argument("--html", type=Path)
    route = commands.add_parser("links")
    route.add_argument("first")
    route.add_argument("second", nargs="?")
    route.add_argument("--depth", type=int)
    route.add_argument("--order", choices=("count", "rarity"), default="count")
    commands.add_parser("telegram").add_argument("--once", action="store_true")
    worker = commands.add_parser("process-inbox")
    worker.add_argument("--watch", action="store_true")
    worker.add_argument("--capture-only", action="store_true")
    worker.add_argument("--projector", type=Path)
    commands.add_parser("retry-inbox").add_argument("id", type=int)
    dismiss_item = commands.add_parser("dismiss-inbox")
    dismiss_item.add_argument("id", type=int)
    dismiss_item.add_argument("--confirm-no-opt-out", action="store_true", required=True)
    commands.add_parser("claims").add_argument("--contact", type=int)
    claim = commands.add_parser("claim")
    claim.add_argument("id", type=int)
    claim.add_argument("action", choices=("accept", "reject", "revoke"))
    claim.add_argument("--contact", type=int, required=True)
    claim.add_argument("--confirm-difference", action="store_true")
    commands.add_parser("enrich-image").add_argument("id", type=int)
    public = commands.add_parser("enrich")
    public.add_argument("contact", type=int)
    public.add_argument("--wikidata", required=True)
    public.add_argument("--confirm-identity", required=True, action="store_true")
    for name in ("mobile-export", "mobile-import"):
        commands.add_parser(name).add_argument("path", type=Path)
    commands.choices["mobile-export"].add_argument("--topics",type=Path,help="Prepare offline related expertise from one topic per line")
    contacts = commands.add_parser("import-contacts", help="Preview local contact files or apply explicitly")
    for source in ("linkedin","apple","google","samsung"):
        contacts.add_argument("--"+source, type=Path)
    contacts.add_argument("--rules",type=Path,default=contact_rules.DEFAULT)
    mode = contacts.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--trial", action="store_true", help="Resume a saved review separate from the live database")
    contacts.add_argument("--details", action="store_true")
    review = commands.add_parser("review-contacts", help="Private visual review on this Mac")
    review.add_argument("--trial", action="store_true", help="Resume saved trial without importing files")
    insights = commands.add_parser("insights",help="Review gaps, changing evidence and shared contexts")
    insights.add_argument("--contact",type=int)
    insights.add_argument("--trial",action="store_true")
    commands.add_parser("import-review")
    resolve = commands.add_parser("resolve-import")
    resolve.add_argument("id",type=int)
    decision = resolve.add_mutually_exclusive_group(required=True)
    decision.add_argument("--contact",type=int)
    decision.add_argument("--new",action="store_true")
    decision.add_argument("--skip",action="store_true")
    args = parser.parse_args()
    if args.command != "telegram":
        os.environ.pop("ND_TELEGRAM_TOKEN", None)
    if args.command == "ask" and args.capabilities:
        print(conversation.CAPABILITIES)
        return
    os.umask(0o077)
    trial = getattr(args, "trial", False)
    if trial:
        if str(args.db) == ":memory:":
            parser.error("Saved trials need a file-backed --db path")
        args.db = args.db.with_name(args.db.name + ".review.sqlite3")
        if args.command in ("review-contacts","insights") and not args.db.exists():
            parser.error("No saved trial here. Start with import-contacts --trial.")
        print(f"Review progress saved separately in {args.db}", file=sys.stderr)
    args.db.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(store.connect(args.db)) as db:
        cmd = args.command
        if cmd == "import-contacts":
            files = [(s,getattr(args,s)) for s in ("linkedin","apple","google","samsung")
                     if getattr(args,s)]
            report = importer.run(db,files,args.apply or trial,args.details,contact_rules.load(args.rules))
            if trial:
                from . import import_review
                report.update(applied=False,review_saved=True)
            print(json.dumps(report,indent=2,ensure_ascii=False))
            if trial:
                import_review.serve(db,trial=True)
            return
        if cmd == "review-contacts":
            from . import import_review
            import_review.serve(db,trial=trial)
            return
        if cmd == "insights":
            from .insights import report
            print(json.dumps(report(db,args.contact),indent=2,ensure_ascii=False))
            return
        if cmd == "import-review":
            for row in importer.pending(db):
                print(json.dumps(row,ensure_ascii=False))
            return
        if cmd == "resolve-import":
            print(json.dumps(importer.resolve(db,args.id,args.contact,args.skip)))
            return
        if cmd == "mobile-export":
            mobile.export(db, args.path, topics=args.topics.read_text(encoding="utf-8").splitlines() if args.topics else ())
            return
        if cmd == "mobile-import":
            print(json.dumps(mobile.receive(db, args.path)))
            return
        if cmd == "claims":
            for row in db.execute("SELECT * FROM claims WHERE ? IS NULL OR contact=? ORDER BY id",
                                  (args.contact, args.contact)):
                item = dict(row)
                if row['state'] == 'pending':
                    item['differences'] = enrichment.conflicts(db, row)
                print(json.dumps(item, ensure_ascii=False))
            return
        if cmd == "claim":
            print(enrichment.review(db, args.id, args.action, contact=args.contact,
                                    confirm=args.confirm_difference))
            return
        if cmd == "enrich-image":
            enrichment.from_image(db, args.id)
            return
        if cmd == "enrich":
            enrichment.wikidata(db, args.contact, args.wikidata)
            return
        if cmd == "process-inbox":
            inbox.run(db, args)
            return
        if cmd in ("retry-inbox", "dismiss-inbox"):
            inbox.decide(db, args.id, cmd == "retry-inbox")
            return
        if cmd == "telegram":
            telegram.listen(db, args.once)
            return
        if cmd == "ask":
            strategy = False if args.literal else True if args.semantic else 'auto'
            if args.words and (args.audio or args.record is not None):
                raise ValueError("Choose text or speech")
            question = speech(args)
            def show(result,trace,spoken=False):
                print(result)
                if args.explain:
                    models = (['Whisper (speech)'] if spoken else []) + trace['models']
                    print("Method · " + trace['route'] + " · Models used for this question · " +
                          (', '.join(models) if models else 'none'))
            trace = {}
            if question is not None or args.words:
                reply,_ = conversation.answer(db, question if question is not None else " ".join(args.words),
                                              related=strategy,trace=trace)
                show(reply,trace,question is not None)
                return
            session = conversation.Session(db)
            previous = None
            while True:
                try:
                    question = input("Ask › ")
                except EOFError:
                    break
                if question.strip().casefold() in ("exit", "quit", ""):
                    break
                try:
                    result, previous = session.answer(question,previous,related=strategy,trace=trace)
                    show(result,trace)
                except ValueError as error:
                    previous = None
                    print(error)
            return
        if cmd == "introduce":
            print(graph.introduction_report(graph.build(db), " ".join(args.target)))
            return
        if cmd == "graph":
            data = graph.build(db)
            if args.html:
                graph.export_html(data, args.html)
            else:
                print(json.dumps(data, indent=2))
            return
        if cmd == "links":
            print(graph.explain(graph.build(db), args.first, args.second, args.depth, args.order))
            return
        if cmd == "duplicates":
            print(json.dumps(list(identities.duplicates(db)), indent=2))
            return
        if cmd == "merge":
            identities.merge(db, args.keep, args.duplicate)
            print(f"Combined records under contact {args.keep}")
            return
        if cmd == "correct":
            identities.correct(db, args.note, args.kind, args.old, args.to)
            print(f"Corrected note {args.note}. Original evidence retained.")
            return
        if cmd in ("person", "who"):
            fetch = lookup.people if cmd == "person" else lookup.find
            results = fetch(db, " ".join(args.terms))
            print(json.dumps(results, indent=2) if args.json else lookup.render(results))
            return
        if cmd == "watch":
            watch.run(db, args.days, args.once)
            return
        if cmd in ("dismiss-reminder", "cancel-reminder"):
            watch.retire(db, args.id, "dismissed" if cmd == "dismiss-reminder" else "cancelled")
            return
        if cmd == "image":
            print(json.dumps(images.stage(db, args.path)))
            return
        if cmd == "attach-image":
            images.review(db, args.id, args.contact, args.name)
            return
        if cmd == "reject-image":
            images.review(db, args.id, None, None)
            return
        if cmd == "preview":
            print(json.dumps(previews.prepare(db, args.task, args.channel, args.recipient,
                                              sys.stdin.read(), args.start, args.end, args.location)))
            return
        if cmd == "preview-decision":
            print(json.dumps(previews.decide(db, args.id, args.decision)))
            return
        if cmd == "note":
            if args.projector and not (args.image and args.staged):
                raise ValueError("Use --projector with --image and --staged")
            if args.person is not None:
                args.contact = lookup.unique_contact(db, args.person)
            body = speech(args)
            if body is None:
                body = sys.stdin.read().strip()
            args.id = store.capture(db, body, args.contact)
            print(f"Captured note {args.id}", flush=True)
            if args.image:
                evidence = intake.attachments(db, args.id, args.image, args.projector)
                print(json.dumps(dict(pending_images=evidence), indent=2), flush=True)
            if args.offline:
                return
        if cmd in ("note", "interpret"):
            data = (intake.interpret(db, args.id) if getattr(args, 'staged', False)
                    else store.propose(db, args.id, lambda n, s: infer(n, s, args.port)))
            print(json.dumps(data, indent=2))
        elif cmd in ("profile", "brief"):
            view = store.profile if cmd == "profile" else store.brief
            print(json.dumps(view(db, args.id), indent=2, ensure_ascii=False))
        elif cmd == "resume-draft":
            store.resume_draft(db, args.id, args.through_note)
        elif cmd == "discard-draft":
            store.discard_draft(db, args.id)
        elif cmd == "resolve-stop":
            store.resolve_stop(db, args.id, args.contact)
        elif cmd == "dismiss-hold":
            store.dismiss_hold(db, args.id)
        elif cmd == "done":
            store.finish(db, args.id)
        elif cmd in ("due", "introductions", "reconnect"):
            views = {"due": store.due, "introductions": store.introductions,
                     "reconnect": lambda db: store.reconnect(db, args.days)}
            for row in views[cmd](db):
                print(json.dumps(row, ensure_ascii=False))
        elif cmd in ("accept", "reject"):
            target = store.decide(db, args.id, cmd == "accept",
                                  link=getattr(args, "contact", None),
                                  confirm_new=getattr(args, "new", False))
            print(f"Recorded for contact {target}" if target else "Rejected")
        else:
            rows = store.search(db, args.words) if cmd == "search" else db.execute(VIEWS[cmd])
            for row in rows:
                item = dict(row)
                if item.get("data"):
                    item["data"] = json.loads(item["data"])
                print(json.dumps(item, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (subprocess.SubprocessError, ValueError, OSError, sqlite3.Error, KeyError, IndexError) as error:
        sys.exit(f"Could not complete command. {error}")
