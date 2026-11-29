import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ClipboardList,
  Database,
  FlaskConical,
  MapPinned,
  ShieldAlert,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { Button } from "../../components/ui/button";
import { api } from "../../services/api";
import { SamplingMap } from "./sampling-map";
function explainError(error: unknown) {
  return error instanceof Error ? error.message : "The service is unavailable.";
}

const headings: Record<
  string,
  { title: string; eyebrow: string; description: string }
> = {
  assessments: {
    title: "Assessment readiness",
    eyebrow: "Environmental intelligence",
    description:
      "Review the real evidence available before any coastal-aquifer screening is attempted.",
  },
  field: {
    title: "Field evidence",
    eyebrow: "Sampling sites & observations",
    description:
      "Register sourced sampling locations and preserve field and laboratory provenance.",
  },
  sampling: {
    title: "Sampling planner",
    eyebrow: "Monitoring network design",
    description:
      "Generate transparent coverage-gap survey candidates only from a polygon you explicitly provide.",
  },
};

export function IntelligencePage() {
  const { pathname } = useLocation();
  const mode = pathname.endsWith("field-data")
    ? "field"
    : pathname.endsWith("sampling-plan")
      ? "sampling"
      : "assessments";
  const heading = headings[mode]!;
  const queryClient = useQueryClient();
  const readiness = useQuery({
    queryKey: ["environmental-readiness"],
    queryFn: api.environmentalReadiness,
  });
  const methods = useQuery({
    queryKey: ["assessment-methods"],
    queryFn: api.assessmentMethods,
  });
  const runs = useQuery({
    queryKey: ["assessment-runs"],
    queryFn: api.assessmentRuns,
  });
  const sites = useQuery({
    queryKey: ["sampling-sites"],
    queryFn: api.samplingSites,
  });
  const samples = useQuery({
    queryKey: ["field-samples"],
    queryFn: api.fieldSamples,
  });
  const labs = useQuery({ queryKey: ["lab-results"], queryFn: api.labResults });
  const plans = useQuery({
    queryKey: ["sampling-plans"],
    queryFn: api.samplingPlans,
  });
  const [aoiText, setAoiText] = useState("");
  const [sourceDescription, setSourceDescription] = useState("");
  const [selectedPlan, setSelectedPlan] = useState("");
  const [selectedCandidate, setSelectedCandidate] = useState<string | null>(
    null,
  );
  const [notice, setNotice] = useState("");
  const [siteForm, setSiteForm] = useState({
    site_code: "",
    name: "",
    site_type: "groundwater_well",
  });
  const [sampleForm, setSampleForm] = useState({
    sample_code: "",
    site_id: "",
    sample_medium: "groundwater",
    collected_at: "",
  });
  const [labForm, setLabForm] = useState({
    sample_id: "",
    parameter_code: "",
    parameter_name: "",
    value: "",
    unit: "mg/L",
  });
  const [csvText, setCsvText] = useState("");
  const [csvPreview, setCsvPreview] = useState<Record<string, unknown> | null>(
    null,
  );
  const candidates = useQuery({
    queryKey: ["sampling-candidates", selectedPlan],
    queryFn: () => api.samplingCandidates(selectedPlan),
    enabled: Boolean(selectedPlan),
  });
  const aoi = useMemo(() => {
    try {
      return aoiText.trim()
        ? (JSON.parse(aoiText) as Record<string, unknown>)
        : null;
    } catch {
      return null;
    }
  }, [aoiText]);
  const createPlan = useMutation({
    mutationFn: () =>
      api.createSamplingPlan({
        aoi_geojson: aoi,
        source_description: sourceDescription,
        candidate_count: 10,
        minimum_separation_m: 500,
      }),
    onSuccess: (plan) => {
      setSelectedPlan(plan.id);
      setNotice(
        "Plan saved. Generate candidates to run the projected spacing method.",
      );
      queryClient.invalidateQueries({ queryKey: ["sampling-plans"] });
    },
  });
  const generate = useMutation({
    mutationFn: () => api.generateSamplingPlan(selectedPlan),
    onSuccess: (result) => {
      setNotice(
        result.status === "blocked_dependency"
          ? "Candidate generation is blocked: projected-distance support is unavailable."
          : `Plan status: ${result.status}. ${result.limitations?.join(" ") ?? ""}`,
      );
      queryClient.invalidateQueries({ queryKey: ["sampling-plans"] });
      queryClient.invalidateQueries({
        queryKey: ["sampling-candidates", selectedPlan],
      });
    },
  });
  const submitRun = useMutation({
    mutationFn: () => api.createAssessment(aoi as Record<string, unknown>),
    onSuccess: (run) => {
      setNotice(
        `Assessment run recorded as ${run.status}. ${run.status === "not_assessable" ? "Required hydrogeological evidence or approved method profile is missing." : ""}`,
      );
      queryClient.invalidateQueries({ queryKey: ["assessment-runs"] });
    },
  });
  const createSite = useMutation({
    mutationFn: () => api.createSamplingSite(siteForm),
    onSuccess: () => {
      setSiteForm({ site_code: "", name: "", site_type: "groundwater_well" });
      queryClient.invalidateQueries({ queryKey: ["sampling-sites"] });
    },
  });
  const createSample = useMutation({
    mutationFn: () =>
      api.createFieldSample({
        ...sampleForm,
        collected_at: new Date(sampleForm.collected_at).toISOString(),
      }),
    onSuccess: () => {
      setSampleForm({ ...sampleForm, sample_code: "", collected_at: "" });
      queryClient.invalidateQueries({ queryKey: ["field-samples"] });
    },
  });
  const createLab = useMutation({
    mutationFn: () =>
      api.createLabResult({
        ...labForm,
        value: labForm.value === "" ? null : Number(labForm.value),
      }),
    onSuccess: () => {
      setLabForm({
        ...labForm,
        parameter_code: "",
        parameter_name: "",
        value: "",
      });
      queryClient.invalidateQueries({ queryKey: ["lab-results"] });
    },
  });
  const importPreview = useMutation({
    mutationFn: () => api.previewFieldImport(csvText),
    onSuccess: setCsvPreview,
  });
  const importCommit = useMutation({
    mutationFn: () =>
      api.commitFieldImport(String(csvPreview?.import_id ?? "")),
    onSuccess: () => {
      setCsvPreview(null);
      queryClient.invalidateQueries({ queryKey: ["field-samples"] });
      queryClient.invalidateQueries({ queryKey: ["lab-results"] });
      queryClient.invalidateQueries({ queryKey: ["sampling-sites"] });
    },
  });
  const updateCandidate = useMutation({
    mutationFn: (status: string) =>
      api.updateCandidate(selectedPlan, selectedCandidate ?? "", {
        status,
        review_note:
          status === "approved" || status === "rejected"
            ? "Reviewed by an authorised operator in the sampling planner."
            : "",
      }),
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: ["sampling-candidates", selectedPlan],
      }),
  });

  return (
    <div className="intel-page">
      <header className="intel-header">
        <div>
          <p className="eyebrow">{heading.eyebrow}</p>
          <h1>{heading.title}</h1>
          <p>{heading.description}</p>
        </div>
        <div
          className="intel-nav"
          aria-label="Environmental intelligence navigation"
        >
          <Link
            aria-current={mode === "assessments" ? "page" : undefined}
            to="/app/assessments"
          >
            Assessments
          </Link>
          <Link
            aria-current={mode === "sampling" ? "page" : undefined}
            to="/app/sampling-plan"
          >
            Sampling planner
          </Link>
          <Link
            aria-current={mode === "field" ? "page" : undefined}
            to="/app/field-data"
          >
            Field data
          </Link>
        </div>
      </header>

      {mode === "assessments" && (
        <>
          <section className="intel-callout" role="status">
            <ShieldAlert size={20} />
            <div>
              <strong>GALDIT screening is currently not assessable</strong>
              <p>
                The application will not calculate a partial index. Required
                aquifer, groundwater-head, shoreline, chemistry and thickness
                evidence must be sourced and reviewed first.
              </p>
            </div>
          </section>
          <section className="intel-panel">
            <div className="intel-panel__title">
              <Database />
              <div>
                <h2>Evidence readiness</h2>
                <p>
                  Counts are queried from stored records. They do not represent
                  scientific confidence.
                </p>
              </div>
            </div>
            {readiness.isPending ? (
              <p>Loading readiness…</p>
            ) : readiness.isError ? (
              <p role="alert">
                Readiness service unavailable: {explainError(readiness.error)}
              </p>
            ) : (
              <>
                <div className="intel-readiness-grid">
                  {readiness.data.items.map((item) => (
                    <article className="intel-readiness-item" key={item.id}>
                      <span
                        className={`intel-state intel-state--${item.status}`}
                      >
                        {item.status.replaceAll("_", " ")}
                      </span>
                      <h3>
                        {item.label}
                        {typeof item.count === "number"
                          ? ` · ${item.count}`
                          : ""}
                      </h3>
                      <p>{item.detail}</p>
                    </article>
                  ))}
                </div>
                <div className="intel-gaps">
                  <h3>GALDIT factor availability</h3>
                  <ul>
                    {readiness.data.galdit.missing_factors.map((factor) => (
                      <li key={factor}>{factor}</li>
                    ))}
                  </ul>
                  <p>{readiness.data.galdit.note}</p>
                </div>
              </>
            )}
          </section>
          <section className="intel-grid-two">
            <div className="intel-panel">
              <h2>Start a review</h2>
              <p>
                Use a real EPSG:4326 GeoJSON Polygon or MultiPolygon. No default
                or approximate study boundary is supplied.
              </p>
              <label className="intel-field">
                Explicit AOI GeoJSON
                <textarea
                  value={aoiText}
                  onChange={(e) => setAoiText(e.target.value)}
                  rows={6}
                  placeholder="Paste a sourced Feature or Polygon GeoJSON here"
                />
              </label>
              <Button
                disabled={
                  !aoi ||
                  submitRun.isPending ||
                  readiness.data?.galdit.status === "eligible_for_review"
                }
                onClick={() => submitRun.mutate()}
              >
                Record readiness review
              </Button>
              {submitRun.error && (
                <p role="alert">{explainError(submitRun.error)}</p>
              )}
            </div>
            <div className="intel-panel">
              <h2>Method profile</h2>
              {methods.data?.map((method) => (
                <article key={method.method_id}>
                  <strong>
                    {method.name} · {method.version}
                  </strong>
                  <p>Weights (reference only): G1 · A3 · L4 · D4 · I1 · T2</p>
                  <p>
                    Rating classes: not configured. Local applicability: not
                    approved.
                  </p>
                  <span className="intel-state intel-state--missing">
                    Not executable
                  </span>
                </article>
              ))}
            </div>
          </section>
          <section className="intel-panel">
            <div className="intel-panel__title">
              <ClipboardList />
              <div>
                <h2>Assessment history</h2>
                <p>
                  Each run preserves its AOI, readiness snapshot and method
                  version.
                </p>
              </div>
            </div>
            {runs.isError ? (
              <p role="alert">Assessment history unavailable.</p>
            ) : !runs.data?.length ? (
              <p>No assessment runs have been recorded.</p>
            ) : (
              runs.data.map((run) => (
                <div className="intel-list-row" key={run.id}>
                  <strong>{run.status}</strong>
                  <span>{String(run.parameters?.method_id ?? "GALDIT")}</span>
                  <time>
                    {run.created_at
                      ? new Date(run.created_at).toLocaleString()
                      : ""}
                  </time>
                  <Link to={`/app/assessments/${run.id}`}>Inspect record</Link>
                </div>
              ))
            )}
          </section>
        </>
      )}

      {mode === "sampling" && (
        <section className="intel-grid-two">
          <div className="intel-panel">
            <div className="intel-panel__title">
              <MapPinned />
              <div>
                <h2>Define a candidate search area</h2>
                <p>
                  Only points inside the supplied valid polygon can be
                  generated.
                </p>
              </div>
            </div>
            <label className="intel-field">
              AOI GeoJSON
              <textarea
                value={aoiText}
                onChange={(e) => setAoiText(e.target.value)}
                rows={9}
                placeholder="Paste sourced Polygon/MultiPolygon GeoJSON"
              />
            </label>
            <label className="intel-field">
              AOI source / provenance description
              <input
                value={sourceDescription}
                onChange={(e) => setSourceDescription(e.target.value)}
                placeholder="Dataset/source and why this search extent is appropriate"
              />
            </label>
            <Button
              disabled={
                !aoi ||
                sourceDescription.trim().length < 5 ||
                createPlan.isPending
              }
              onClick={() => createPlan.mutate()}
            >
              Save sampling-plan version
            </Button>
            {createPlan.error && (
              <p role="alert">{explainError(createPlan.error)}</p>
            )}
            {selectedPlan && (
              <Button
                disabled={generate.isPending}
                onClick={() => generate.mutate()}
              >
                Generate coverage candidates
              </Button>
            )}
            {generate.error && (
              <p role="alert">{explainError(generate.error)}</p>
            )}
            {notice && <p role="status">{notice}</p>}
            {candidates.data?.length ? (
              <div
                className="sampling-candidate-list"
                aria-label="Generated candidate sites"
              >
                <h3>Survey candidates</h3>
                {candidates.data.map((candidate) => (
                  <button
                    className="sampling-candidate-row"
                    key={candidate.id}
                    type="button"
                    aria-pressed={selectedCandidate === candidate.id}
                    onClick={() => setSelectedCandidate(candidate.id)}
                  >
                    <strong>Candidate {candidate.rank}</strong>
                    <span>
                      {candidate.nearest_verified_site_distance_m === null
                        ? "No verified groundwater site for comparison"
                        : `${Math.round(candidate.nearest_verified_site_distance_m)} m from nearest verified site`}
                    </span>
                    <small>
                      {candidate.status} · requires field verification
                    </small>
                  </button>
                ))}
              </div>
            ) : null}
          </div>
          <div className="intel-panel">
            <h2>Candidate methodology</h2>
            <p>
              Coverage gap only: a projected hexagonal grid, ranked by distance
              to the nearest verified groundwater well/observation
              well/piezometer. Current implementation does not claim land
              eligibility.
            </p>
            <ul>
              <li>No ocean/river exclusion without sourced hydrography.</li>
              <li>
                Candidate locations are survey hypotheses, not existing wells.
              </li>
              <li>
                Physical access, permissions, safety and well existence require
                field verification.
              </li>
              <li>No intrusion-risk values or GALDIT scores are computed.</li>
            </ul>
            <h3>Recommended evidence to collect</h3>
            <p>
              Groundwater level with datum, temperature, pH, calibrated
              conductivity, and laboratory chloride, sodium, calcium, magnesium,
              bicarbonate/carbonate and sulfate; consider bromide or isotopes
              where justified.
            </p>
          </div>
          <div className="intel-panel intel-span-two">
            <h2>Candidate map</h2>
            <p>
              Only the explicitly supplied plan geometry and generated candidate
              coordinates are shown.
            </p>
            <SamplingMap
              geometry={
                (plans.data?.find((plan) => plan.id === selectedPlan)
                  ?.aoi_snapshot?.geojson as Record<string, unknown> | null) ??
                aoi
              }
              candidates={candidates.data ?? []}
              selectedId={selectedCandidate}
              onSelect={setSelectedCandidate}
            />
            {selectedCandidate && candidates.data && (
              <div className="intel-candidate-detail" role="status">
                {(() => {
                  const candidate = candidates.data.find(
                    (item) => item.id === selectedCandidate,
                  );
                  return candidate ? (
                    <>
                      <strong>
                        Candidate {candidate.rank}: coverage-gap survey
                        hypothesis
                      </strong>
                      <p>{candidate.explanation}</p>
                      <p>
                        Coordinates:{" "}
                        {candidate.geometry.coordinates[0].toFixed(5)},{" "}
                        {candidate.geometry.coordinates[1].toFixed(5)} (WGS 84)
                      </p>
                      <p>
                        Physical access, site suitability, permissions and
                        safety require field verification.
                      </p>
                      <div className="intel-form-inline">
                        <Button
                          disabled={updateCandidate.isPending}
                          onClick={() => updateCandidate.mutate("approved")}
                        >
                          Approve candidate plan
                        </Button>
                        <Button
                          disabled={updateCandidate.isPending}
                          onClick={() => updateCandidate.mutate("rejected")}
                        >
                          Reject candidate
                        </Button>
                      </div>
                      {updateCandidate.error && (
                        <p role="alert">
                          {explainError(updateCandidate.error)}
                        </p>
                      )}
                    </>
                  ) : null;
                })()}
              </div>
            )}
            <h2>Saved plan versions</h2>
            {plans.isError ? (
              <p role="alert">Plan service unavailable.</p>
            ) : plans.data?.length ? (
              plans.data.map((plan) => (
                <button
                  className="intel-plan-row"
                  key={plan.id}
                  onClick={() => setSelectedPlan(plan.id)}
                  type="button"
                >
                  <strong>Version {plan.version}</strong>
                  <span>
                    {plan.method} · {plan.status}
                  </span>
                  <small>{plan.id}</small>
                </button>
              ))
            ) : (
              <p>No candidate plans yet.</p>
            )}
          </div>
        </section>
      )}

      {mode === "field" && (
        <>
          <section className="intel-callout">
            <FlaskConical />
            <div>
              <strong>No field records are seeded.</strong>
              <p>
                This page reports real database records only. Field data entry
                APIs are available to operators; no demonstration observations
                have been added.
              </p>
            </div>
          </section>
          <section className="intel-metric-grid">
            <div>
              <span>Sampling sites</span>
              <strong>
                {sites.data?.length ?? (sites.isError ? "Unavailable" : "—")}
              </strong>
            </div>
            <div>
              <span>Field samples</span>
              <strong>
                {samples.data?.length ??
                  (samples.isError ? "Unavailable" : "—")}
              </strong>
            </div>
            <div>
              <span>Laboratory results</span>
              <strong>
                {labs.data?.length ?? (labs.isError ? "Unavailable" : "—")}
              </strong>
            </div>
          </section>
          <section className="intel-grid-two">
            <div className="intel-panel">
              <h2>Sampling sites</h2>
              {sites.isError ? (
                <p role="alert">Site API unavailable.</p>
              ) : !sites.data?.length ? (
                <p>
                  No sampling sites registered. Registration endpoint: POST
                  /api/v1/field/sites. New coordinates remain unverified.
                </p>
              ) : (
                <div className="intel-table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Site</th>
                        <th>Type</th>
                        <th>Coordinates</th>
                        <th>Aquifer</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sites.data.map((site) => (
                        <tr key={site.id}>
                          <td>
                            {site.site_code} · {site.name}
                          </td>
                          <td>{site.site_type}</td>
                          <td>{site.coordinate_status}</td>
                          <td>{site.aquifer_type ?? "Not recorded"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <details className="intel-entry-form">
                <summary>Register a sourced sampling site</summary>
                <form
                  onSubmit={(event) => {
                    event.preventDefault();
                    createSite.mutate();
                  }}
                >
                  <label className="intel-field">
                    Site identifier
                    <input
                      required
                      minLength={2}
                      value={siteForm.site_code}
                      onChange={(event) =>
                        setSiteForm({
                          ...siteForm,
                          site_code: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label className="intel-field">
                    Site name
                    <input
                      required
                      minLength={2}
                      value={siteForm.name}
                      onChange={(event) =>
                        setSiteForm({ ...siteForm, name: event.target.value })
                      }
                    />
                  </label>
                  <label className="intel-field">
                    Site type
                    <select
                      value={siteForm.site_type}
                      onChange={(event) =>
                        setSiteForm({
                          ...siteForm,
                          site_type: event.target.value,
                        })
                      }
                    >
                      <option value="groundwater_well">Groundwater well</option>
                      <option value="observation_well">Observation well</option>
                      <option value="piezometer">Piezometer</option>
                      <option value="surface_water">Surface water</option>
                      <option value="estuary">Estuary</option>
                      <option value="seawater_reference">
                        Seawater reference
                      </option>
                      <option value="other">Other</option>
                    </select>
                  </label>
                  <p>
                    Coordinates and aquifer details remain unrecorded until
                    sourced. New sites are not automatically verified.
                  </p>
                  <Button disabled={createSite.isPending}>Save site</Button>
                </form>
                {createSite.error && (
                  <p role="alert">{explainError(createSite.error)}</p>
                )}
              </details>
            </div>
            <div className="intel-panel">
              <h2>Field & laboratory evidence</h2>
              {samples.isError || labs.isError ? (
                <p role="alert">Field evidence service unavailable.</p>
              ) : (
                <>
                  <p>
                    {samples.data?.length ?? 0} samples ·{" "}
                    {labs.data?.length ?? 0} analytical results
                  </p>
                  <p>
                    Sample and measurement units, laboratory methods and
                    detection-limit qualifiers are preserved by the API.
                  </p>
                  <details className="intel-entry-form">
                    <summary>Record a field sample</summary>
                    <form
                      onSubmit={(event) => {
                        event.preventDefault();
                        createSample.mutate();
                      }}
                    >
                      <label className="intel-field">
                        Sample identifier
                        <input
                          required
                          value={sampleForm.sample_code}
                          onChange={(event) =>
                            setSampleForm({
                              ...sampleForm,
                              sample_code: event.target.value,
                            })
                          }
                        />
                      </label>
                      <label className="intel-field">
                        Sampling site
                        <select
                          required
                          value={sampleForm.site_id}
                          onChange={(event) =>
                            setSampleForm({
                              ...sampleForm,
                              site_id: event.target.value,
                            })
                          }
                        >
                          <option value="">Select a site</option>
                          {sites.data?.map((site) => (
                            <option key={site.id} value={site.id}>
                              {site.site_code} · {site.name}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="intel-field">
                        Sample medium
                        <select
                          value={sampleForm.sample_medium}
                          onChange={(event) =>
                            setSampleForm({
                              ...sampleForm,
                              sample_medium: event.target.value,
                            })
                          }
                        >
                          <option value="groundwater">Groundwater</option>
                          <option value="surface_water">Surface water</option>
                          <option value="estuary">Estuary</option>
                          <option value="river_creek">River/creek</option>
                          <option value="seawater_reference">
                            Seawater reference
                          </option>
                          <option value="other">Other</option>
                        </select>
                      </label>
                      <label className="intel-field">
                        Collection time
                        <input
                          required
                          type="datetime-local"
                          value={sampleForm.collected_at}
                          onChange={(event) =>
                            setSampleForm({
                              ...sampleForm,
                              collected_at: event.target.value,
                            })
                          }
                        />
                      </label>
                      <Button
                        disabled={!sampleForm.site_id || createSample.isPending}
                      >
                        Save sample
                      </Button>
                    </form>
                    {createSample.error && (
                      <p role="alert">{explainError(createSample.error)}</p>
                    )}
                  </details>
                  <details className="intel-entry-form">
                    <summary>Record a laboratory result</summary>
                    <form
                      onSubmit={(event) => {
                        event.preventDefault();
                        createLab.mutate();
                      }}
                    >
                      <label className="intel-field">
                        Sample
                        <select
                          required
                          value={labForm.sample_id}
                          onChange={(event) =>
                            setLabForm({
                              ...labForm,
                              sample_id: event.target.value,
                            })
                          }
                        >
                          <option value="">Select a sample</option>
                          {samples.data?.map((sample) => (
                            <option key={sample.id} value={sample.id}>
                              {sample.sample_code}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="intel-field">
                        Parameter code
                        <input
                          required
                          value={labForm.parameter_code}
                          onChange={(event) =>
                            setLabForm({
                              ...labForm,
                              parameter_code: event.target.value,
                            })
                          }
                        />
                      </label>
                      <label className="intel-field">
                        Parameter name
                        <input
                          required
                          value={labForm.parameter_name}
                          onChange={(event) =>
                            setLabForm({
                              ...labForm,
                              parameter_name: event.target.value,
                            })
                          }
                        />
                      </label>
                      <div className="intel-form-inline">
                        <label className="intel-field">
                          Value
                          <input
                            type="number"
                            step="any"
                            value={labForm.value}
                            onChange={(event) =>
                              setLabForm({
                                ...labForm,
                                value: event.target.value,
                              })
                            }
                          />
                        </label>
                        <label className="intel-field">
                          Reported unit
                          <input
                            required
                            value={labForm.unit}
                            onChange={(event) =>
                              setLabForm({
                                ...labForm,
                                unit: event.target.value,
                              })
                            }
                          />
                        </label>
                      </div>
                      <Button
                        disabled={!labForm.sample_id || createLab.isPending}
                      >
                        Save result
                      </Button>
                    </form>
                    {createLab.error && (
                      <p role="alert">{explainError(createLab.error)}</p>
                    )}
                  </details>
                </>
              )}
            </div>
          </section>
          <section className="intel-panel">
            <h2>CSV import preview</h2>
            <p>
              Paste a CSV matching the documented field-import template. Preview
              validates rows; commit is explicit and auditable.
            </p>
            <label className="intel-field">
              CSV contents
              <textarea
                rows={6}
                value={csvText}
                onChange={(event) => {
                  setCsvText(event.target.value);
                  setCsvPreview(null);
                }}
              />
            </label>
            <Button
              disabled={!csvText.trim() || importPreview.isPending}
              onClick={() => importPreview.mutate()}
            >
              Validate preview
            </Button>
            {importPreview.error && (
              <p role="alert">{explainError(importPreview.error)}</p>
            )}
            {csvPreview && (
              <div className="intel-callout" role="status">
                <pre>{JSON.stringify(csvPreview, null, 2)}</pre>
                <Button
                  disabled={importCommit.isPending}
                  onClick={() => importCommit.mutate()}
                >
                  Commit validated import
                </Button>
              </div>
            )}
            {importCommit.error && (
              <p role="alert">{explainError(importCommit.error)}</p>
            )}
          </section>
          <section className="intel-callout intel-callout--caution">
            <AlertTriangle />
            <div>
              <strong>Sensor status</strong>
              <p>
                Existing ESP32 TDS-probe data remains raw voltage response in
                mV. There is no approved calibration record, so it is excluded
                from groundwater chemistry and GALDIT.
              </p>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
