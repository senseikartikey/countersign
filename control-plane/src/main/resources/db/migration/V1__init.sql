CREATE TABLE incident (
  id            text PRIMARY KEY,
  symptom       jsonb NOT NULL,
  state         text NOT NULL CHECK (state IN ('DETECTED','INVESTIGATING','PROPOSED','VERIFYING','AWAITING_APPROVAL',
                  'MERGING','RECONCILING','CLOSED','ESCALATED','REJECTED','EXPIRED','ROLLED_BACK','FAILED')),
  state_seq     int  NOT NULL DEFAULT 0,
  detail        text NOT NULL DEFAULT '',
  opened_at     timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

-- One row per try of the agent.
CREATE TABLE proposal (
  incident_id   text NOT NULL REFERENCES incident,
  attempt       int  NOT NULL,
  proposer      text NOT NULL,
  body          jsonb NOT NULL,
  PRIMARY KEY (incident_id, attempt)
);

-- One row per verification. `binding` is a hash of everything the verdict is about.
CREATE TABLE verdict (
  incident_id   text NOT NULL,
  attempt       int  NOT NULL,
  round         int  NOT NULL,
  result        text NOT NULL CHECK (result IN ('PASS','REJECT','INCONCLUSIVE')),
  body          jsonb NOT NULL,
  build         jsonb NOT NULL,
  binding       text NOT NULL UNIQUE,
  PRIMARY KEY (incident_id, attempt, round),
  FOREIGN KEY (incident_id, attempt) REFERENCES proposal
);

CREATE TABLE decision (
  binding       text PRIMARY KEY REFERENCES verdict (binding),
  approver      text NOT NULL,
  approved      boolean NOT NULL,
  note          text NOT NULL DEFAULT '',
  decided_at    timestamptz NOT NULL DEFAULT now()
);

-- Whoever proposes never approves. The API checks this too; the database has the last word.
CREATE FUNCTION no_self_approval() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF EXISTS (SELECT 1 FROM verdict v JOIN proposal p USING (incident_id, attempt)
             WHERE v.binding = NEW.binding AND p.proposer = NEW.approver) THEN
    RAISE EXCEPTION 'the proposer cannot approve';
  END IF;
  IF NEW.approved AND EXISTS (SELECT 1 FROM verdict WHERE binding = NEW.binding AND result = 'REJECT') THEN
    RAISE EXCEPTION 'a rejected proposal cannot be approved';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER no_self_approval BEFORE INSERT ON decision FOR EACH ROW EXECUTE FUNCTION no_self_approval();

-- One incident at a time may change a pipeline.
CREATE TABLE pipeline_lock (
  pipeline      text PRIMARY KEY,
  holder        text NOT NULL,
  taken_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_event (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  incident_id   text NOT NULL REFERENCES incident,
  seq           int  NOT NULL,
  actor         text NOT NULL,
  action        text NOT NULL,
  detail        text NOT NULL DEFAULT '',
  at            timestamptz NOT NULL DEFAULT now(),
  UNIQUE (incident_id, seq, action)
);

GRANT USAGE ON SCHEMA public TO control_app;
GRANT SELECT, INSERT ON incident, proposal, verdict, decision, audit_event, pipeline_lock TO control_app;
GRANT UPDATE (state, state_seq, detail, updated_at) ON incident TO control_app;
GRANT DELETE ON pipeline_lock TO control_app;
