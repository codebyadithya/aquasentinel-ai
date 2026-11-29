"""Add field evidence, assessment profiles/runs, sampling plans and narratives.

Revision ID: 20261124_0007
Revises: 20261124_0006
"""
from alembic import op

revision = "20261124_0007"
down_revision = "20261124_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL/PostGIS is the supported production database. This reviewed
    # SQL migration keeps the spatial types and checks explicit.
    op.execute("""
    CREATE TABLE sampling_sites (
      id uuid PRIMARY KEY, site_code varchar(80) NOT NULL UNIQUE, name varchar(240) NOT NULL,
      site_type varchar(32) NOT NULL CHECK(site_type IN ('groundwater_well','observation_well','piezometer','surface_water','estuary','seawater_reference','other')),
      geometry geometry(POINT,4326), coordinate_status varchar(20) NOT NULL DEFAULT 'not_provided' CHECK(coordinate_status IN ('unverified','verified','not_provided')),
      coordinate_source varchar(300), coordinate_source_url varchar(1000), coordinate_method text, coordinate_notes text,
      coordinate_verified_by uuid REFERENCES users(id) ON DELETE SET NULL, coordinate_verified_at timestamptz,
      monitoring_station_id uuid REFERENCES monitoring_stations(id) ON DELETE SET NULL, aquifer_identifier varchar(240), aquifer_type varchar(160),
      hydraulic_conductivity_m_day numeric(14,6), total_depth_m numeric(10,3), aquifer_thickness_m numeric(10,3), hydrogeology_source varchar(300), hydrogeology_reference varchar(1000), casing_diameter_mm numeric(10,2),
      screen_top_m numeric(10,3), screen_bottom_m numeric(10,3), ground_elevation_m numeric(12,4), vertical_datum varchar(160),
      construction_details text, provenance jsonb NOT NULL DEFAULT '{}'::jsonb, is_active boolean NOT NULL DEFAULT true,
      deleted_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
      CHECK(coordinate_status <> 'verified' OR (geometry IS NOT NULL AND coordinate_source IS NOT NULL AND coordinate_verified_by IS NOT NULL AND coordinate_verified_at IS NOT NULL)),
      CHECK(total_depth_m IS NULL OR total_depth_m > 0), CHECK(hydraulic_conductivity_m_day IS NULL OR hydraulic_conductivity_m_day > 0),
      CHECK(aquifer_thickness_m IS NULL OR aquifer_thickness_m > 0)
    )""")
    op.execute("CREATE INDEX ix_sampling_sites_geometry_gist ON sampling_sites USING gist(geometry)")
    op.execute("CREATE INDEX ix_sampling_sites_type_active ON sampling_sites(site_type,is_active)")
    op.execute("""
    CREATE TABLE field_samples (
      id uuid PRIMARY KEY, sample_code varchar(120) NOT NULL UNIQUE,
      site_id uuid NOT NULL REFERENCES sampling_sites(id) ON DELETE RESTRICT,
      sample_medium varchar(32) NOT NULL CHECK(sample_medium IN ('groundwater','surface_water','estuary','river_creek','seawater_reference','other')),
      collected_at timestamptz NOT NULL, sampling_depth_m numeric(10,3) CHECK(sampling_depth_m IS NULL OR sampling_depth_m >= 0),
      collection_method varchar(240), campaign varchar(240), field_observations jsonb NOT NULL DEFAULT '{}'::jsonb,
      notes text, collected_by_user_id uuid REFERENCES users(id) ON DELETE SET NULL, field_instrument varchar(240),
      preservation_method varchar(240), laboratory_name varchar(240), chain_of_custody varchar(240),
      quality_status varchar(20) NOT NULL DEFAULT 'unreviewed' CHECK(quality_status IN ('unreviewed','accepted','flagged','rejected')),
      source_reference varchar(500), source_metadata jsonb NOT NULL DEFAULT '{}'::jsonb, quality_reviewed_by_user_id uuid REFERENCES users(id) ON DELETE SET NULL, quality_reviewed_at timestamptz, quality_notes text, is_active boolean NOT NULL DEFAULT true,
      deleted_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX ix_field_samples_site_collected ON field_samples(site_id,collected_at)")
    op.execute("""
    CREATE TABLE laboratory_results (
      id uuid PRIMARY KEY, sample_id uuid NOT NULL REFERENCES field_samples(id) ON DELETE RESTRICT,
      parameter_code varchar(80) NOT NULL, parameter_name varchar(160) NOT NULL, value numeric(20,8), reported_value varchar(120), unit varchar(80) NOT NULL,
      detection_limit numeric(20,8) CHECK(detection_limit IS NULL OR detection_limit >= 0), qualifier varchar(32),
      analytical_uncertainty numeric(20,8) CHECK(analytical_uncertainty IS NULL OR analytical_uncertainty >= 0),
      method varchar(240), laboratory varchar(240), instrument varchar(240), measured_at timestamptz,
      source_unit varchar(80), source_value varchar(120), quality_flags jsonb NOT NULL DEFAULT '[]'::jsonb,
      source_metadata jsonb NOT NULL DEFAULT '{}'::jsonb, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX ix_laboratory_results_sample_parameter ON laboratory_results(sample_id,parameter_code)")
    op.execute("""
    CREATE TABLE groundwater_level_observations (
      id uuid PRIMARY KEY, site_id uuid NOT NULL REFERENCES sampling_sites(id) ON DELETE RESTRICT,
      measured_at timestamptz NOT NULL, depth_to_water_m numeric(12,4) CHECK(depth_to_water_m IS NULL OR depth_to_water_m >= 0),
      measuring_point varchar(240), measuring_point_elevation_m numeric(12,4), vertical_datum varchar(160),
      water_level_elevation_m numeric(12,4), measurement_method varchar(240), source_reference varchar(500),
      measured_by_user_id uuid REFERENCES users(id) ON DELETE SET NULL, quality_status varchar(20) NOT NULL DEFAULT 'unreviewed' CHECK(quality_status IN ('unreviewed','accepted','flagged','rejected')), quality_reviewed_by_user_id uuid REFERENCES users(id) ON DELETE SET NULL, quality_reviewed_at timestamptz, quality_notes text,
      created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX ix_groundwater_levels_site_measured ON groundwater_level_observations(site_id,measured_at)")
    op.execute("""
    CREATE TABLE sensor_calibrations (
      id uuid PRIMARY KEY, device_id uuid NOT NULL REFERENCES iot_devices(id) ON DELETE RESTRICT, version integer NOT NULL CHECK(version > 0),
      sensor_model varchar(200), manufacturer varchar(200), calibrated_at timestamptz NOT NULL, method text NOT NULL,
      reference_instrument varchar(240) NOT NULL, reference_standard varchar(500), equation jsonb NOT NULL,
      diagnostics jsonb NOT NULL DEFAULT '{}'::jsonb, valid_from timestamptz, valid_until timestamptz,
      operating_range jsonb NOT NULL DEFAULT '{}'::jsonb, status varchar(20) NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','proposed','approved','rejected','expired')),
      created_by_user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT, reviewed_by_user_id uuid REFERENCES users(id) ON DELETE SET NULL,
      reviewed_at timestamptz, review_notes text, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
      CHECK(valid_from IS NULL OR valid_until IS NULL OR valid_from < valid_until), UNIQUE(device_id,version)
    )""")
    op.execute("CREATE INDEX ix_sensor_calibrations_device_status ON sensor_calibrations(device_id,status)")
    op.execute("""
    CREATE TABLE sensor_calibration_points (
      id uuid PRIMARY KEY, calibration_id uuid NOT NULL REFERENCES sensor_calibrations(id) ON DELETE CASCADE,
      raw_voltage_mv numeric(10,3) NOT NULL, reference_conductivity_us_cm numeric(14,4) NOT NULL CHECK(reference_conductivity_us_cm > 0),
      reference_temperature_c numeric(8,3), measured_at timestamptz NOT NULL, details jsonb NOT NULL DEFAULT '{}'::jsonb
    )""")
    op.execute("""
    CREATE TABLE assessment_method_profiles (
      id uuid PRIMARY KEY, method_id varchar(80) NOT NULL, version varchar(40) NOT NULL, name varchar(240) NOT NULL,
      scientific_reference text NOT NULL, factor_definitions jsonb NOT NULL, weights jsonb NOT NULL, rating_classes jsonb NOT NULL DEFAULT '{}'::jsonb,
      configuration jsonb NOT NULL DEFAULT '{}'::jsonb, approval_status varchar(24) NOT NULL DEFAULT 'unapproved',
      approved_by_user_id uuid REFERENCES users(id) ON DELETE SET NULL, approved_at timestamptz, approved_scope varchar(240),
      created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(method_id,version)
    )""")
    op.execute("""
    CREATE TABLE assessment_runs (
      id uuid PRIMARY KEY, submitted_by_user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
      method_profile_id uuid NOT NULL REFERENCES assessment_method_profiles(id) ON DELETE RESTRICT,
      status varchar(32) NOT NULL DEFAULT 'not_assessable', stage varchar(80) NOT NULL DEFAULT 'readiness',
      progress_percent integer NOT NULL DEFAULT 0 CHECK(progress_percent BETWEEN 0 AND 100), aoi_snapshot jsonb NOT NULL,
      selected_inputs jsonb NOT NULL, readiness_report jsonb NOT NULL, parameters jsonb NOT NULL, results jsonb NOT NULL DEFAULT '{}'::jsonb,
      provenance jsonb NOT NULL DEFAULT '{}'::jsonb, validation_status varchar(40) NOT NULL DEFAULT 'not_independently_validated',
      error_detail text, started_at timestamptz, completed_at timestamptz, idempotency_key varchar(64) NOT NULL UNIQUE,
      created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX ix_assessment_runs_status_created ON assessment_runs(status,created_at)")
    op.execute("""
    CREATE TABLE sampling_plans (
      id uuid PRIMARY KEY, created_by_user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT, version integer NOT NULL DEFAULT 1,
      parent_plan_id uuid REFERENCES sampling_plans(id) ON DELETE SET NULL, aoi_snapshot jsonb NOT NULL, method varchar(80) NOT NULL,
      parameters jsonb NOT NULL, evidence_snapshot jsonb NOT NULL DEFAULT '{}'::jsonb, status varchar(24) NOT NULL DEFAULT 'draft',
      created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX ix_sampling_plans_owner_created ON sampling_plans(created_by_user_id,created_at)")
    op.execute("""
    CREATE TABLE sampling_candidates (
      id uuid PRIMARY KEY, plan_id uuid NOT NULL REFERENCES sampling_plans(id) ON DELETE CASCADE, geometry geometry(POINT,4326) NOT NULL,
      candidate_type varchar(32) NOT NULL DEFAULT 'groundwater_survey_candidate', rank integer NOT NULL CHECK(rank > 0),
      nearest_verified_site_distance_m numeric(14,2), nearby_site_count integer NOT NULL DEFAULT 0 CHECK(nearby_site_count >= 0),
      criteria jsonb NOT NULL, evidence_sources jsonb NOT NULL DEFAULT '[]'::jsonb, explanation text NOT NULL,
      limitations jsonb NOT NULL DEFAULT '[]'::jsonb, required_field_actions jsonb NOT NULL DEFAULT '[]'::jsonb,
      status varchar(48) NOT NULL DEFAULT 'awaiting_field_verification' CHECK(status IN ('proposed','awaiting_field_verification','field_accessible','existing_accessible_site_confirmed','approved','rejected','sample_collected')),
      review_note text, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX ix_sampling_candidates_geometry_gist ON sampling_candidates USING gist(geometry)")
    op.execute("CREATE INDEX ix_sampling_candidates_plan_status ON sampling_candidates(plan_id,status)")
    op.execute("""
    CREATE TABLE environmental_imports (
      id uuid PRIMARY KEY, submitted_by_user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
      source_name varchar(240) NOT NULL, source_reference varchar(1000), file_checksum varchar(64), status varchar(24) NOT NULL,
      row_count integer NOT NULL DEFAULT 0, accepted_count integer NOT NULL DEFAULT 0, rejected_count integer NOT NULL DEFAULT 0,
      report jsonb NOT NULL DEFAULT '{}'::jsonb, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("""
    CREATE TABLE assessment_narratives (
      id uuid PRIMARY KEY, assessment_run_id uuid NOT NULL REFERENCES assessment_runs(id) ON DELETE CASCADE,
      provider varchar(40) NOT NULL, model varchar(120), prompt_version varchar(40) NOT NULL,
      evidence_snapshot jsonb NOT NULL, narrative jsonb NOT NULL, generated_at timestamptz NOT NULL DEFAULT now(),
      created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX ix_assessment_narratives_run_created ON assessment_narratives(assessment_run_id,created_at)")


def downgrade() -> None:
    # Explicit reverse-order removal; never invoked automatically.
    for table in (
        "assessment_narratives", "environmental_imports", "sampling_candidates",
        "sampling_plans", "assessment_runs", "assessment_method_profiles",
        "sensor_calibration_points", "sensor_calibrations", "groundwater_level_observations",
        "laboratory_results", "field_samples", "sampling_sites",
    ):
        op.execute(f'DROP TABLE {table}')
