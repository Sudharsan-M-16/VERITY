import {UserMessage, node, group, button, amount, badge, human, callout, facts, moment} from "./ui.js";

const states = ["MATCHED","PENDING","AMOUNT_MISMATCH","AMBIGUOUS","INVALID_LIFECYCLE","ECONOMIC_CONFLICT"];
const reasons = {
  EXACT_PAYMENT_REFERENCE_AGREES:"The order and processor capture agree on the exact payment reference and amount.",
  EXPLICIT_PAYOUT_NET_AGREES:"The declaration and eligible bank movements agree with the expected net.",
  INVALID_LIFECYCLE:"The source events do not form a valid lifecycle. Check the linked originals, returns and reversals.",
  PROCESSING_DATA_ERROR:"A record could not be posted. Ask an administrator to inspect the failed receipt and confirm a repair before retrying.",
  REFUND_AND_DISPUTE_EXCEED_CAPTURE:"Refunds and outstanding chargeback debits together exceed the capture. Check each processor debit and its linked reversals. An order can agree with the capture while this exposure remains open.",
  PROCESSOR_REPORTED_CAPTURE_FAILURE:"A processor failure conflicts with the merchant record. Check the capture outcome before resolving.",
  ORDER_REFERENCE_DIFFERS:"The order and capture point to different order references. Verify both originals.",
  BANK_DECLARATION_REFERENCE_DIFFERS:"The bank movement points to a different declaration. Verify the exact reference before allocating.",
  CAPTURE_AMOUNT_DIFFERS:"The capture differs from the merchant order. Check the processor and order receipts together.",
  BANK_NET_DIFFERS:"The bank amount differs from the expected net. Check the fees, returns and bank movements.",
  DECLARATION_MEMBER_TOTAL_DIFFERS:"The processor declaration differs from the net of its members.",
  MULTIPLE_BANK_SETTLEMENTS:"Multiple bank movements lack an unambiguous split link. Review allocation evidence.",
  MULTIPLE_PAYOUT_DECLARATIONS:"More than one declaration competes for this payout. No declaration is assumed.",
  MANUAL_ALLOCATION_REQUIRES_REVIEW:"An operator allocation requires review. Check ownership before interpreting this decision.",
  BANK_CANDIDATE_LIMIT_EXCEEDED:"Bank candidates exceed the active rule limit. Review the pinned candidate evidence.",
  AWAITING_BANK_EVIDENCE:"No eligible bank movement yet. A pending decision is not a confirmed loss.",
  BANK_WINDOW_CLOSED:"Bank evidence is missing after the bank window closed.",
  ECONOMIC_CONFLICT:"The source records disagree about an economic effect. Review the receipts before taking action.",
  UNPROCESSED_EVIDENCE:"Related evidence is still processing. Refresh after the queue drains.",
  MISSING_EXACT_REFERENCE_COUNTERPART:"The matching order or capture has not been recorded for this exact reference.",
  MULTIPLE_EXACT_REFERENCE_CANDIDATES:"Several order or capture records share this reference. No candidate was chosen.",
  PROCESSOR_WINDOW_CLOSED:"No capture was found before the processor window closed.",
  MERCHANT_WINDOW_CLOSED:"No order was found before the merchant window closed.",
  NO_CAPTURE_MEMBERS:"No eligible member capture has been recorded.",
  NO_DECLARATION:"The processor declaration has not yet been recorded."
};
export function reasoning(code) {
  return reasons[code] ?? (human(code) + ". Check the source evidence before drawing a conclusion.");
}

export function disclosure(title,data) {
  const details = node("details");
  details.append(node("summary", title),node("pre",JSON.stringify(data,null,2)));
  return details;
}

export function records({body,api,has,openPage,table,pageCollection,selection,form,action}) {
  const jump = (name,ref,text=ref) => button(text,()=>openPage(name,{ref}),null,"link");
  const inspectJournal = (field,value) => button(value,()=>openPage("Ledger",{[field]:value}),null,"link");
  const related = row => {
    const links = group("links");
    if (row.paymentRef) links.append(jump("Transactions",row.paymentRef));
    if (row.payoutRef) links.append(jump("Settlements",row.payoutRef));
    return links.childNodes.length ? links : "—";
  };

  async function evidence(panel,kind,ref,data,close,caseId) {
    const pay = kind === "payments";
    const title = node("h2", pay ? "Payment" : "Payout");
    title.tabIndex = -1;
    const cash = value => amount(value,data.currency);
    const actions = group("actions",button("Back to results",close,"back"));
    if (caseId || !["MATCHED","PENDING"].includes(data.status)) {
      actions.append(button("Open investigation",()=>openPage("Investigations",{id:caseId || (pay?"payment:":"")+ref}),"folder","primary"));
    }
    if (!pay) actions.append(button("Inspect allocation",()=>openPage("Allocations",{ref}),"assignment"));
    const summary = group("panel stack",group("split",group("record-title",title,node("strong",ref),badge(data.status)),actions),
      callout(human(data.reason),reasoning(data.reason)));
    if (pay && data.excessDebitMinor != null) {
      summary.append(facts([["Debits above capture",cash(data.excessDebitMinor)]]),
        node("p","Refunds plus chargebacks less linked chargeback reversals, above the captured amount. Fees are excluded.","hint"));
    }
    if (!pay) {
      summary.append(group("breakdown",
        facts([["Gross captures",cash(data.grossMinor)],["Processing fees",cash(data.feeMinor)],
          ["Refunds",cash(data.refundMinor)],["Chargebacks",cash(data.chargebackMinor)],
          ["Chargeback reversals",cash(data.chargebackReversalMinor)]]),
        facts([["Expected net",cash(data.expectedNetMinor)],["Declared net",cash(data.declaredNetMinor)],
          ["Observed net",cash(data.observedNetMinor)],["Bank window",data.sourceWindowComplete ? "Complete" : "Incomplete"],
          ["Bank cutoff",moment(data.bankCutoff)]])),
        node("p","Expected net is gross less fees, refunds and chargebacks plus chargeback reversals. An approved shortfall posts separately. It does not alter the bank record.","hint"));
      if (data.allocatedEventIds?.length) summary.append(group("stack",node("h3","Allocated evidence"),
        ...data.allocatedEventIds.map(id=>node("code",id,"digest"))));
    }
    panel.append(summary);
    const amounts = [data.expectedMinor ?? data.expectedNetMinor,data.observedMinor ?? data.observedNetMinor,data.deltaMinor];
    table("Reconciliation in INR",["Reference","Status","Expected","Observed","Observed minus expected"],
      [[ref,badge(data.status,true),...amounts.map(cash)]],panel);
    const details = disclosure("Original decision · Rule " + data.ruleVersion,data);
    const history = group("stack");
    panel.append(history,details);
    title.focus();
    await pageCollection(history,"Evidence lifecycle","console/" + kind + "/" + encodeURIComponent(ref) + "/lifecycle",
      "auditId",["Recorded at","Occurred at","Source","Delivery","Event","Action","Amount (minor)","Currency","Receipt",pay ? "Payout" : "Payment"],
      row => [moment(row.recordedAt),moment(row.occurredAt),row.source,row.sourceEventId,row.eventType,row.action,
        row.amountMinor,row.currency,has("AUDITOR") ? inspectJournal("eventId",row.eventId) : row.eventId,
        pay ? (row.payoutRef && jump("Settlements",row.payoutRef)) : (row.paymentRef && jump("Transactions",row.paymentRef))]);
  }

  function projections(kind, options={}) {
    const pay = kind === "payments";
    const label = pay ? "Payment" : "Payout";
    const evidencePanel = group("stack record-detail");
    const results = group("stack");
    const detail = selection(evidencePanel);
    let returnTo;
    function close() {
      detail.clear();
      if (returnTo?.isConnected) returnTo.focus();
      else filters.elements.prefix.focus();
    }
    async function show(ref,signal,id) {
      if (!ref || ref === "." || ref === "..") throw new UserMessage("Enter an exact " + label.toLowerCase() + " reference.");
      returnTo = document.activeElement;
      return detail.show(kind + "/" + encodeURIComponent(ref),signal,data=>evidence(evidencePanel,kind,ref,data,close,id));
    }
    const lookup = form([["ref","Reference",{max:150,initial:options.ref || "",placeholder:"Exact ID"}]],
      "Find " + label.toLowerCase(),({ref},signal)=>show(ref.trim(),signal));
    lookup.className = "lookup";
    const choices = [...states,...(pay ? ["STATUS_MISMATCH","MISSING_PROCESSOR","MISSING_MERCHANT"] : ["MISSING_BANK"])];
    const filters = form([
      ["prefix","Reference prefix",{required:false,max:150,placeholder:pay ? "e.g. TXN-" : "e.g. STL-",type:"search"}],
      ["status","Matching status",{required:false,choices:[["","All statuses"],...choices.map(k=>[k,human(k)])]}],
      ["sort","Sort by",{choices:[["reference_asc","Reference A–Z"],["reference_desc","Reference Z–A"],["newest","Newest decision"]],initial:options.sort || "reference_asc"}],
      ["from","From (UTC)",{required:false,type:"date"}],["to","Before (UTC)",{required:false,type:"date"}]
    ],"Filter " + kind,async query=>{
      if (query.from && query.to && query.from >= query.to) {
        expand(true);
        filters.elements.to.focus();
        throw new UserMessage("Choose an end date after the start. The end day is excluded.");
      }
      await load(query);
    });
    filters.className = "filters";
    const more = button("",()=>expand(more.getAttribute("aria-expanded") !== "true"),null,"more-filters");
    filters.firstElementChild.after(more);
    function expand(open) {
      more.setAttribute("aria-expanded",String(open));
      const {status,sort,from,to} = filters.elements;
      const selected = [status.value,sort.value!=="reference_asc",from.value,to.value].filter(Boolean).length;
      more.textContent = (open ? "Hide filters" : "More filters") + (selected ? " (" + selected + ")" : "");
    }
    const refresh = ()=>expand(more.getAttribute("aria-expanded") === "true");
    filters.addEventListener("change",refresh);
    filters.addEventListener("invalid",()=>expand(true),true);
    expand(false);
    const reset = action("Clear filters",async () => {
      filters.reset();
      refresh();
      await load(values());
      filters.elements.prefix.focus();
    },null,"quiet");
    filters.append(reset);
    const host = options.host || body;
    host.append(group("panel stack tools-panel",filters,lookup),evidencePanel,results);
    const values = () => Object.fromEntries(new FormData(filters));
    function load(query) {
      detail.clear();
      results.replaceChildren();
      const list = group("stack");
      results.append(list);
      const cursor = query.sort === "newest" ? row=>({after:row.reference,before:row.decidedAt}) : "reference";
      return pageCollection(list,label+" results","console/"+kind,cursor,
        ["Reference","Decision","Expected","Observed","Difference","Last decision","Reason"],
        row=>[action(row.reference,signal=>show(row.reference,signal,row.caseId),null,"link ref-link"),
          badge(row.status),amount(row.expectedMinor,row.currency),amount(row.observedMinor,row.currency),
          amount(row.deltaMinor,row.currency,row.deltaMinor?.startsWith("-")?"negative":""),moment(row.decidedAt),human(row.reason)],
        Object.fromEntries(Object.entries(query).filter(([,value])=>value!=="")),()=>detail.clear());
    }
    const start = load(values());
    return options.ref ? Promise.all([start,show(options.ref,options.signal)]) : start;
  }

  function reconciliation(signal, {scope="payments"}={}) {
    const tabs = group("segments");
    const content = group("stack");
    const options = [["payments","Payments"],["payouts","Payouts"]];
    if (has("AUDITOR")) options.push(["matches","Movement ownership"]);
    const controls = new Map();
    for (const [id,text] of options) {
      const control = action(text,()=>select(id));
      control.setAttribute("aria-pressed","false");
      controls.set(id,control);
      tabs.append(control);
    }
    async function select(key) {
      for (const [id,item] of controls) item.setAttribute("aria-pressed",String(id === key));
      const target = group("stack");
      content.replaceChildren(target);
      if (key !== "matches") {
        target.append(callout(key === "payments" ? "Order to capture" : "Processor to bank",
          key === "payments" ? "Compare the merchant order with the recorded processor capture. Pending evidence may still arrive. For manual outcomes, open Investigations." :
          "Compare the expected net with bank evidence. Open a payout to trace explicit splits. An allocation is distinct from an approved shortfall."));
        return projections(key,{host:target,signal});
      }
      const result = group("stack");
      target.append(form([["asOf","Ownership cutoff (ISO 8601)",{max:40,required:false,placeholder:"Latest if blank"}]],
        "Review ownership",({asOf},next)=>load(asOf.trim(),next)),result);
      async function load(when,request) {
        const panel = group("stack");
        result.replaceChildren(panel);
        const cutoff = when || (await api("reports/integrity",{signal:request})).asOf;
        if (request.aborted || !panel.isConnected) return;
        panel.append(callout("Ownership at " + cutoff,
          "Shows manual and automatic allocations still active at this cutoff. A recommendation is not an approval. Payout links open the current evidence."));
        return pageCollection(panel,"Allocated movements","matches","payoutRef",
          ["Payout","Ownership","Decided at","Decision","Recommendation","Evidence receipts"],
          r=>[jump("Settlements",r.payoutRef),r.ownership,moment(r.decidedAt),r.decisionId,
            r.recommendationId ? button(r.recommendationId,()=>openPage("Allocations",{ref:r.payoutRef,id:r.recommendationId}),null,"link") : null,
            group("links",...r.eventIds.map(id=>inspectJournal("eventId",id)))],{asOf:cutoff});
      }
      return load("",signal);
    }
    body.append(group("split",tabs,button("View investigations",()=>openPage("Investigations"),"folder")),content);
    return select(scope);
  }

  function accountName(code) {
    const label = node("span",null,"acct");
    const words = code.split("_");
    words.forEach((word,i)=>{
      if (i>0) label.append("_",node("wbr"));
      label.append(word);
    });
    return label;
  }

  function ledger(signal, query={}) {
    const selected = group("stack");
    const balance = selection(selected);
    const accounts = node("details");
    accounts.append(node("summary","Accounts and normal balances"));
    const explain = node("p","Normal-side postings increase an account balance. Opposite-side postings reduce it. The balance at an effective cutoff can include late postings. Use Reports for a historical snapshot.","fine-print");
    accounts.append(explain,selected);
    body.append(accounts);
    const journal = group("stack"), journalInfo = group("stack");
    const filter = form([["by","Find by",{choices:[["journalId","Journal ID"],["eventId","Receipt ID"],["reverses","Reverses journal"]],
      initial:Object.keys(query)[0] || "journalId"}],["value","Identifier",{max:36,initial:Object.values(query)[0] || "",placeholder:"Full UUID"}]],
      "Find journal",({by,value})=>{
        if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(value.trim())) throw new UserMessage("Enter a full journal or receipt UUID.");
        return load({[by]:value.trim()});
      });
    filter.append(action("All journals",()=>{
      filter.elements.value.value = "";
      return load({});
    }));
    body.append(filter,journalInfo,journal);
    const fetchAccounts = async () => {
      const rows = await api("ledger/accounts",{signal});
      if (signal.aborted) return;
      table("Accounts",["Account","Currency","Normal side"],rows.map(row=>[
        action(row.accountCode,request=>balance.show("ledger/accounts/" + encodeURIComponent(row.accountCode) + "/balance",request,
          r=>{
            const title = node("h2", r.accountCode+" balance");
            title.tabIndex = -1;
            selected.append(group("panel",title,facts([["Balance",amount(r.balanceMinor,r.currency)],
              ["Normal side",human(r.normalSide)],["Effective cutoff",moment(r.effectiveCutoff)]])));
            title.focus();
          }),null,"link"),row.currency,row.normalSide]),accounts);
    };
    const show = (row,source) => {
      const title = node("h2","Journal details");
      title.tabIndex = -1;
      const key = row.journalId;
      const links = group("actions",button("Find compensating entries",()=>openPage("Ledger",{reverses:key}),"search"));
      if (row.reversalOf) links.append(button("View original journal",()=>openPage("Ledger",{journalId:row.reversalOf}),"book"));
      const lines = group("stack");
      table("Journal entries",["Side","Account","Currency","Amount","Exact paise"],[
        ["Debit",row.debit,row.currency,amount(row.debitMinor,row.currency),row.debitMinor],
        ["Credit",row.credit,row.currency,amount(row.creditMinor,row.currency),row.creditMinor]],lines);
      const origin = row.eventType || (row.shortfallReversalId ? "Shortfall reversal" : "Shortfall adjustment");
      journalInfo.replaceChildren(group("panel stack",
        group("split",group("record-title",title,badge(row.balanced ? "BALANCED" : "CHECK_REQUIRED")),
          button("Back to journals",()=>{journalInfo.replaceChildren(); source.focus();},"back")),
        facts([["Journal",key],["Origin",human(origin)],["Delivery",row.sourceEventId],
          ["Receipt",row.eventId],["Adjustment",row.adjustmentId],["Reversal proposal",row.shortfallReversalId],
          ["Reverses",row.reversalOf],["Effective",moment(row.effectiveAt)],["Posted",moment(row.postedAt)],
          ["Related records",related(row)],["Economic effect",row.economicEffectKey]]),lines,links));
      title.focus();
    };
    function load(where) {
      const panel = group("stack");
      journal.replaceChildren(panel);
      journalInfo.replaceChildren();
      if (where.eventId) panel.append(node("p","Only posted events have a journal. Order, declaration and window receipts may carry evidence without a posting.","hint"));
      return pageCollection(panel,"Posted journals","ledger/journals","journalId",
        ["Journal","Debit","Credit","Amount (minor units)","Currency","Effective at","Evidence","Reverses journal"],
        r=>[button(r.journalId,event=>show(r,event.currentTarget),null,"link uuid"),accountName(r.debit),accountName(r.credit),r.amountMinor,r.currency,
          moment(r.effectiveAt),node("span",r.eventId ?? r.adjustmentId ?? r.shortfallReversalId,"uuid"),
          r.reversalOf && inspectJournal("journalId",r.reversalOf)],where,()=>journalInfo.replaceChildren());
    }
    return Promise.all([fetchAccounts(),load(query)]);
  }

  function audit(operators) {
    const result = group("stack");
    body.append(form([["action",operators ? "Operator action prefix" : "Action prefix",
      {required:false,max:50,placeholder:operators ? "e.g. PAYOUT_" : "e.g. DONE"}]],
      operators ? "Filter operator audit" : "Filter audit",query=>load(query)),result);
    function record(r) {
      if (r.action.startsWith("PAYMENT_")) return jump("Transactions",r.reference);
      if (/^(PAYOUT_|ALLOCATION_|RELEASE_|REVERSAL_)/.test(r.action)) return jump("Settlements",r.reference);
      if (r.action === "RUN_ACCEPTED") return button(r.reference,()=>openPage("Reconciliation runs",{id:r.reference}),null,"link");
      return r.reference;
    }
    function load(query) {
      result.replaceChildren();
      if (operators) return pageCollection(result,"Operator activity","console/operator-audit",
        r=>({before:r.at,cursor:r.id}),["Action","Reference","Actor","Recorded at","Audit key"],
        r=>[r.action,record(r),r.actor,moment(r.at),r.id],query);
      return pageCollection(result,"Receipt audit events","console/audit","auditId",
        ["Action","Receipt","Actor","Recorded at","Correlation ID","Source","Event","Related records"],
        r=>[r.action,r.eventId ? inspectJournal("eventId",r.eventId) : null,r.actor,moment(r.recordedAt),
          r.correlationId,r.source,r.eventType,related(r)],query);
    }
    return load({});
  }
  return {projections,reconciliation,ledger,audit};
}
