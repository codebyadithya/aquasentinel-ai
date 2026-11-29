import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Compass,
  Layers3,
  Menu,
  Radio,
  ShieldCheck,
  Sparkles,
  Waves,
  X,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Parallax } from "../components/motion/parallax";
import { Reveal } from "../components/motion/reveal";
import { Badge, StatusBadge } from "../components/ui/badge";
import { IconButton, LinkButton } from "../components/ui/button";
import { SectionHeading } from "../components/ui/surface";

const capabilities = [
  {
    index: "01",
    icon: Layers3,
    title: "Earth observation",
    text: "Place coastal systems in satellite-derived surface context, with product provenance and acquisition time preserved.",
    stage: "Planned capability",
  },
  {
    index: "02",
    icon: Radio,
    title: "Field telemetry",
    text: "Bring physical sensor observations into a reliable record, with device identity and measurement quality in view.",
    stage: "Prototype integration",
  },
  {
    index: "03",
    icon: Compass,
    title: "Explainable assessment",
    text: "Connect evidence to transparent indicators and monitoring priorities that can be reviewed and field-verified.",
    stage: "Methodology in progress",
  },
];

function SiteHeader() {
  const [menuOpen, setMenuOpen] = useState(false);
  const closeMenu = () => setMenuOpen(false);

  return (
    <header className="site-header">
      <div className="site-header__inner page-container">
        <Link
          aria-label="AquaSentinel AI home"
          className="site-brand"
          onClick={closeMenu}
          to="/"
        >
          <img alt="AquaSentinel AI" src="/branding/logo-wordmark.png" />
        </Link>
        <nav
          aria-label="Main navigation"
          className={`site-nav ${menuOpen ? "site-nav--open" : ""}`}
        >
          <a href="#platform" onClick={closeMenu}>
            Platform
          </a>
          <a href="#capabilities" onClick={closeMenu}>
            Capabilities
          </a>
          <a href="#principles" onClick={closeMenu}>
            Scientific principles
          </a>
          <a
            className="site-nav__mobile-cta"
            href="#study-area"
            onClick={closeMenu}
          >
            Study area <ArrowUpRight aria-hidden="true" size={15} />
          </a>
        </nav>
        <a className="site-header__cta" href="#study-area">
          Explore the pilot <ArrowUpRight aria-hidden="true" size={15} />
        </a>
        <IconButton
          aria-expanded={menuOpen}
          aria-label={menuOpen ? "Close navigation" : "Open navigation"}
          className="site-header__menu"
          label={menuOpen ? "Close navigation" : "Open navigation"}
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? <X size={19} /> : <Menu size={19} />}
        </IconButton>
      </div>
    </header>
  );
}

function AbstractEvidenceGraphic() {
  return (
    <div
      className="evidence-visual"
      aria-label="Abstract illustration of connected environmental evidence"
    >
      <div aria-hidden="true" className="evidence-visual__grid" />
      <svg
        aria-hidden="true"
        className="contour-art"
        fill="none"
        viewBox="0 0 720 540"
        xmlns="http://www.w3.org/2000/svg"
      >
        <path d="M-42 368C67 334 84 245 177 244c78-1 107 78 186 78 89 0 106-84 195-83 64 1 92 37 173 7" />
        <path d="M-50 393C61 359 99 273 181 274c72 1 101 75 182 76 89 1 111-83 196-81 59 1 101 38 172 11" />
        <path d="M-50 420c118-34 147-100 233-97 67 2 107 67 174 68 88 2 121-75 198-70 65 4 99 36 179 17" />
        <path d="M-40 446c132-30 158-80 240-77 63 2 104 56 171 58 85 2 130-61 201-58 70 4 108 34 169 20" />
        <path d="M-40 474c128-27 179-59 247-57 61 2 105 48 168 49 86 1 136-51 206-47 62 3 110 28 160 20" />
        <path d="M65 166c39-53 92-78 159-76 57 2 87 37 139 37 56 0 77-34 136-33 49 0 85 21 118 50" />
        <path d="M80 190c39-48 88-71 144-68 56 2 90 38 141 38 57 0 81-35 137-34 50 1 83 23 111 48" />
        <path d="M104 214c37-40 74-59 121-57 51 2 88 36 139 37 55 1 82-32 134-32 45 1 72 18 99 37" />
        <path d="M137 239c31-31 58-45 91-44 49 1 91 34 138 34 51 0 81-30 127-29 36 1 60 12 82 26" />
        <path d="M196 111c23-21 55-33 87-31 33 2 54 18 88 19 35 1 55-17 89-17 26 0 48 8 65 20" />
        <path d="M455 129c21 12 44 19 67 17 26-2 43-13 64-12 21 1 39 9 56 21" />
        <path d="M254 301c20-16 43-24 69-22 28 2 47 14 73 14 28 0 48-12 74-12 24 0 43 9 60 19" />
      </svg>
      <div className="evidence-visual__orbit evidence-visual__orbit--one" />
      <div className="evidence-visual__orbit evidence-visual__orbit--two" />
      <div className="visual-caption visual-caption--top">
        <span className="visual-caption__glyph">
          <Waves size={15} />
        </span>
        <div>
          <strong>Coastal systems</strong>
          <span>Evidence, brought into context</span>
        </div>
      </div>
      <div className="visual-stack">
        <div className="visual-stack__heading">
          <div>
            <span className="kicker">A connected platform</span>
            <h2>
              One evidence base.
              <br />
              Clearer decisions.
            </h2>
          </div>
          <span aria-hidden="true" className="visual-stack__mark">
            AS<span>AI</span>
          </span>
        </div>
        <div className="visual-stack__rows">
          <div className="visual-row">
            <span className="visual-row__icon visual-row__icon--blue">
              <Layers3 size={17} />
            </span>
            <span className="visual-row__label">
              <strong>Earth observation</strong>
              <small>Satellite context</small>
            </span>
            <Badge tone="neutral">Planned</Badge>
          </div>
          <div className="visual-row">
            <span className="visual-row__icon visual-row__icon--teal">
              <Radio size={17} />
            </span>
            <span className="visual-row__label">
              <strong>Field telemetry</strong>
              <small>Physical observations</small>
            </span>
            <Badge tone="brand">Prototype</Badge>
          </div>
          <div className="visual-row">
            <span className="visual-row__icon visual-row__icon--sand">
              <Compass size={17} />
            </span>
            <span className="visual-row__label">
              <strong>Explainable assessment</strong>
              <small>Traceable interpretation</small>
            </span>
            <Badge tone="neutral">In progress</Badge>
          </div>
        </div>
        <div className="visual-stack__foot">
          <ShieldCheck aria-hidden="true" size={15} />
          <span>Measured, derived and proposed information stay distinct.</span>
        </div>
      </div>
      <div className="visual-caption visual-caption--bottom">
        <span className="visual-caption__line" />
        <div>
          <strong>Conceptual platform model</strong>
          <span>No map or observation data shown</span>
        </div>
      </div>
    </div>
  );
}

function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="page-container site-footer__inner">
        <div className="site-footer__brand">
          <img alt="" height="38" src="/branding/logo.png" width="38" />
          <span>
            AquaSentinel AI<small>Environmental intelligence</small>
          </span>
        </div>
        <p>
          Coastal Freshwater Monitoring &amp; Intrusion Vulnerability Assessment
          Platform
        </p>
        <span className="site-footer__region">
          Netravati–Gurupura · Karnataka, India
        </span>
        {import.meta.env.DEV && (
          <Link className="site-footer__dev" to="/__design-system">
            Design system <ArrowUpRight size={13} />
          </Link>
        )}
      </div>
    </footer>
  );
}

export function HomePage() {
  return (
    <div className="marketing-site">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <SiteHeader />
      <main id="main-content">
        <section aria-labelledby="hero-title" className="hero" id="platform">
          <div className="page-container hero__grid">
            <div className="hero__copy">
              <Reveal>
                <div className="hero__meta">
                  <p className="eyebrow">Environmental intelligence</p>
                  <StatusBadge label="Platform foundation" tone="brand" />
                </div>
                <h1 id="hero-title">
                  A clearer view of <em>coastal freshwater.</em>
                </h1>
                <p className="hero__lede">
                  Bringing satellite context, physical measurements and
                  explainable analysis together for coastal freshwater
                  monitoring.
                </p>
                <div className="hero__actions">
                  <LinkButton
                    href="#capabilities"
                    icon={<ArrowRight aria-hidden="true" size={17} />}
                  >
                    Explore the platform
                  </LinkButton>
                  <LinkButton
                    href="#principles"
                    icon={<ArrowDown aria-hidden="true" size={16} />}
                    variant="quiet"
                  >
                    Our scientific principles
                  </LinkButton>
                </div>
                <div className="hero__footnote">
                  <span aria-hidden="true" className="hero__footnote-rule" />A
                  foundation build · Pilot focus in coastal Karnataka
                </div>
              </Reveal>
            </div>
            <Reveal className="hero__art-wrap" delay={0.12}>
              <Parallax className="hero__parallax" distance={14}>
                <AbstractEvidenceGraphic />
              </Parallax>
            </Reveal>
          </div>
          <div aria-hidden="true" className="hero__bottom-rule page-container">
            <span>01 / 04</span>
            <span>Evidence · Context · Clarity</span>
          </div>
        </section>

        <section
          aria-labelledby="capabilities-title"
          className="capability-section section-space"
          id="capabilities"
        >
          <div className="page-container">
            <Reveal>
              <SectionHeading
                description="A modular platform designed to make each source of evidence more useful when considered together."
                eyebrow="Designed around evidence"
                id="capabilities-title"
                title="From observation to understanding."
              />
            </Reveal>
            <div className="capability-grid">
              {capabilities.map((item, index) => {
                const Icon = item.icon;
                return (
                  <Reveal
                    className="capability-card-wrap"
                    delay={index * 0.08}
                    key={item.index}
                  >
                    <article className="capability-card">
                      <div className="capability-card__top">
                        <span>{item.index}</span>
                        <Icon aria-hidden="true" size={21} strokeWidth={1.65} />
                      </div>
                      <h3>{item.title}</h3>
                      <p>{item.text}</p>
                      <div className="capability-card__bottom">
                        <span>{item.stage}</span>
                        <ArrowUpRight aria-hidden="true" size={15} />
                      </div>
                    </article>
                  </Reveal>
                );
              })}
            </div>
          </div>
        </section>

        <section
          aria-labelledby="approach-title"
          className="approach-section"
          id="approach"
        >
          <div className="page-container approach-grid">
            <Reveal>
              <div className="approach-intro">
                <p className="eyebrow">A disciplined approach</p>
                <h2 id="approach-title">
                  Make every layer
                  <br />
                  of evidence <em>legible.</em>
                </h2>
                <p>
                  Observations, derived indicators and recommendations need
                  different levels of confidence. AquaSentinel is being built to
                  keep those distinctions visible.
                </p>
                <a className="text-link" href="#principles">
                  How we think about evidence{" "}
                  <ArrowRight aria-hidden="true" size={16} />
                </a>
              </div>
            </Reveal>
            <div className="approach-steps">
              <Reveal delay={0.06}>
                <article className="approach-step">
                  <span className="approach-step__number">A</span>
                  <div>
                    <h3>Observe with provenance</h3>
                    <p>
                      Keep source, timing and acquisition context attached to
                      the information they describe.
                    </p>
                  </div>
                  <span className="approach-step__stage">Foundation</span>
                </article>
              </Reveal>
              <Reveal delay={0.13}>
                <article className="approach-step">
                  <span className="approach-step__number">B</span>
                  <div>
                    <h3>Measure in the field</h3>
                    <p>
                      Preserve the physical measurement and its calibration
                      status without overstating what it means.
                    </p>
                  </div>
                  <span className="approach-step__stage">Prototype</span>
                </article>
              </Reveal>
              <Reveal delay={0.2}>
                <article className="approach-step">
                  <span className="approach-step__number">C</span>
                  <div>
                    <h3>Interpret transparently</h3>
                    <p>
                      Show the reasoning behind indicators and keep proposed
                      monitoring locations open to verification.
                    </p>
                  </div>
                  <span className="approach-step__stage">In progress</span>
                </article>
              </Reveal>
            </div>
          </div>
        </section>

        <section
          aria-labelledby="principles-title"
          className="principles-section section-space"
          id="principles"
        >
          <div aria-hidden="true" className="principles-section__texture" />
          <div className="page-container principles-grid">
            <Reveal>
              <div className="principles-copy">
                <p className="eyebrow">Scientific integrity, by design</p>
                <h2 id="principles-title">
                  Useful insight begins with <em>honest limits.</em>
                </h2>
                <p>
                  Environmental intelligence is only as credible as the evidence
                  and assumptions behind it. The platform will make those
                  boundaries explicit.
                </p>
                <LinkButton
                  href="#study-area"
                  icon={<ArrowRight size={16} />}
                  variant="inverse"
                >
                  See the pilot focus
                </LinkButton>
              </div>
            </Reveal>
            <div className="principle-list">
              <Reveal>
                <div className="principle-item">
                  <span>01</span>
                  <div>
                    <h3>Surface is not subsurface</h3>
                    <p>
                      Satellite observations do not directly measure underground
                      groundwater salinity.
                    </p>
                  </div>
                  <ShieldCheck aria-hidden="true" size={18} />
                </div>
              </Reveal>
              <Reveal delay={0.08}>
                <div className="principle-item">
                  <span>02</span>
                  <div>
                    <h3>Voltage is not calibrated EC</h3>
                    <p>
                      The prototype reports sensor output in millivolts. It does
                      not claim verified conductivity or TDS.
                    </p>
                  </div>
                  <ShieldCheck aria-hidden="true" size={18} />
                </div>
              </Reveal>
              <Reveal delay={0.16}>
                <div className="principle-item">
                  <span>03</span>
                  <div>
                    <h3>Recommendations need the field</h3>
                    <p>
                      Candidate sampling locations remain proposals until their
                      locations and suitability are verified.
                    </p>
                  </div>
                  <ShieldCheck aria-hidden="true" size={18} />
                </div>
              </Reveal>
            </div>
          </div>
        </section>

        <section
          aria-labelledby="study-area-title"
          className="study-section section-space"
          id="study-area"
        >
          <div className="page-container study-panel">
            <Parallax className="study-panel__art" distance={9}>
              <div aria-hidden="true" className="study-contours">
                <svg
                  fill="none"
                  viewBox="0 0 550 470"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path d="M-15 105C84 38 152 61 222 98s117 64 196 27c50-23 92-54 151-50" />
                  <path d="M-20 133C78 67 146 88 217 124s119 67 202 29c51-23 96-50 151-46" />
                  <path d="M-22 165c95-63 161-40 232-6 77 38 125 67 207 32 53-23 100-49 154-43" />
                  <path d="M-24 201c88-58 153-39 229-5 81 37 132 65 214 31 57-24 105-45 158-39" />
                  <path d="M-28 241c84-50 149-32 224 2 84 38 139 65 225 31 58-23 106-41 159-34" />
                  <path d="M-29 284c78-44 145-26 217 7 87 40 149 65 234 32 60-23 108-35 159-27" />
                  <path d="M-31 332c75-40 139-18 211 12 89 39 153 63 242 30 62-23 107-31 157-21" />
                  <path d="M84 23c63-23 101-14 150 6 45 18 80 19 124 1 37-16 71-19 110-10" />
                </svg>
              </div>
            </Parallax>
            <Reveal className="study-panel__copy">
              <p className="eyebrow">Initial pilot geography</p>
              <h2 id="study-area-title">
                Grounded in a living coastal system.
              </h2>
              <p>
                The first study focus is the Netravati–Gurupura estuarine and
                coastal freshwater region in Karnataka, India. Verified
                boundaries and monitoring locations will be introduced as their
                source data is established.
              </p>
              <div className="study-panel__location">
                <span className="study-panel__location-mark">
                  <Compass aria-hidden="true" size={18} />
                </span>
                <span>
                  <strong>Netravati–Gurupura</strong>
                  <small>Karnataka, India · Pilot focus</small>
                </span>
              </div>
              <Badge tone="neutral">No station coordinates shown</Badge>
            </Reveal>
          </div>
        </section>

        <section aria-label="Platform foundation note" className="closing-note">
          <div className="page-container closing-note__inner">
            <span className="closing-note__icon">
              <Sparkles aria-hidden="true" size={17} />
            </span>
            <p>
              A platform foundation in progress.{" "}
              <span>
                Operational datasets, maps and assessments will appear when
                verified and ready.
              </span>
            </p>
            <a href="#platform" aria-label="Return to top">
              <ArrowUpRight aria-hidden="true" size={17} />
            </a>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
