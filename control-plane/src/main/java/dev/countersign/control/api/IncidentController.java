package dev.countersign.control.api;

import dev.countersign.control.Settings;
import dev.countersign.control.store.IncidentStore;
import dev.countersign.control.workflow.IncidentWorkflow;
import dev.countersign.control.workflow.Messages.Start;
import io.temporal.client.WorkflowClient;
import io.temporal.client.WorkflowExecutionAlreadyStarted;
import io.temporal.client.WorkflowOptions;
import java.security.Principal;
import java.util.List;
import java.util.Map;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/incidents")
class IncidentController {
  record Details(IncidentStore.Summary incident, String awaiting, Map<String, Object> packet) {}

  /** `binding` says exactly which verdict the person was looking at. */
  record DecisionRequest(String binding, boolean approved, String note) {}

  private final IncidentStore store;
  private final WorkflowClient temporal;
  private final Settings settings;

  IncidentController(IncidentStore store, WorkflowClient temporal, Settings settings) {
    this.store = store;
    this.temporal = temporal;
    this.settings = settings;
  }

  @GetMapping
  List<IncidentStore.Summary> list() {
    return store.list();
  }

  @GetMapping("/{id}")
  Details one(@PathVariable String id) {
    var incident = store.find(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    String awaiting = "AWAITING_APPROVAL".equals(incident.state()) ? workflow(id).awaiting() : "";
    return new Details(incident, awaiting, store.packet(id));
  }

  /** What the agent thought, asked and was told. Written by the agent's worker, so treat every word of it as untrusted text. */
  @GetMapping(value = "/{id}/transcripts/{attempt}", produces = MediaType.APPLICATION_JSON_VALUE)
  Resource transcript(@PathVariable String id, @PathVariable int attempt) {
    var incident = store.find(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    var file = new FileSystemResource(settings.transcripts().resolve(incident.id() + "-a" + attempt + ".json"));
    if (!file.exists()) {
      throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
    return file;
  }

  /** Called by the detector. Reporting the same symptom twice starts nothing new. */
  @PostMapping
  @ResponseStatus(HttpStatus.ACCEPTED)
  Map<String, String> open(@RequestBody Map<String, Object> symptom) {
    if (!(symptom.get("id") instanceof String id) || !id.matches("inc-[a-z0-9-]{1,80}")) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "id must look like inc-...");
    }
    store.open(id, symptom);
    var options = WorkflowOptions.newBuilder().setWorkflowId(id).setTaskQueue("control")
        .setWorkflowIdReusePolicy(io.temporal.api.enums.v1.WorkflowIdReusePolicy.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE).build();
    try {
      WorkflowClient.start(temporal.newWorkflowStub(IncidentWorkflow.class, options)::run, new Start(symptom, settings.approvalWindow().toSeconds()));
    } catch (WorkflowExecutionAlreadyStarted e) {
      // known already
    }
    return Map.of("id", id);
  }

  @PostMapping("/{id}/decision")
  @ResponseStatus(HttpStatus.ACCEPTED)
  void decide(@PathVariable String id, @RequestBody DecisionRequest request, Principal person) {
    store.find(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    String awaiting = workflow(id).awaiting();
    if (awaiting.isEmpty() || !awaiting.equals(request.binding())) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "this is not what is waiting for approval; reload and look again");
    }
    String note = request.note() == null ? "" : request.note();
    try {
      if (!store.decide(id, awaiting, person.getName(), request.approved(), note)) {
        throw new ResponseStatusException(HttpStatus.CONFLICT, "somebody already decided otherwise");
      }
    } catch (DataAccessException e) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "the decision was refused", e);
    }
    workflow(id).decisionRecorded();
  }

  private IncidentWorkflow workflow(String id) {
    return temporal.newWorkflowStub(IncidentWorkflow.class, id);
  }
}
