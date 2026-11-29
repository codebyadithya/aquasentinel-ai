import {
  ArrowLeft,
  ArrowRight,
  Bell,
  ChevronDown,
  CircleHelp,
  Compass,
  Ellipsis,
  Info,
  Layers3,
  Moon,
  Radio,
  Search,
  ShieldCheck,
  Sun,
  Waves,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Parallax } from "../components/motion/parallax";
import { Reveal } from "../components/motion/reveal";
import { Badge, StatusBadge } from "../components/ui/badge";
import { Button, IconButton, LinkButton } from "../components/ui/button";
import { Breadcrumb } from "../components/ui/breadcrumb";
import { Dialog } from "../components/ui/dialog";
import {
  DropdownContent,
  DropdownItem,
  DropdownRoot,
  DropdownTrigger,
} from "../components/ui/dropdown-menu";
import { Checkbox, Input, Label, Select } from "../components/ui/form-controls";
import { EmptyState, Skeleton, Toast } from "../components/ui/feedback";
import { Separator, SectionHeading, Surface } from "../components/ui/surface";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "../components/ui/tabs";
import { Tooltip } from "../components/ui/tooltip";

const swatches = [
  { name: "Deep navy", value: "#08304C", role: "Sampled from supplied symbol" },
  { name: "Teal", value: "#14A3A5", role: "Sampled from supplied artwork" },
  {
    name: "Wordmark navy",
    value: "#022B47",
    role: "Sampled from wordmark glyph",
  },
  {
    name: "Page neutral",
    value: "#F7F9F8",
    role: "Recommended interface neutral",
  },
  { name: "Ink", value: "#102D3C", role: "Recommended interface neutral" },
  {
    name: "Soft surface",
    value: "#EEF6F4",
    role: "Recommended interface neutral",
  },
];

function ShowcaseHeader({
  dark,
  onToggleTheme,
}: {
  dark: boolean;
  onToggleTheme: () => void;
}) {
  return (
    <header className="showcase-header">
      <div className="page-container showcase-header__inner">
        <Link className="showcase-brand" to="/">
          <img alt="AquaSentinel AI" src="/branding/logo-wordmark.png" />
          <span>Design system</span>
        </Link>
        <div className="showcase-header__actions">
          <Badge tone="warning">Development only</Badge>
          <Button
            aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
            className="theme-toggle"
            icon={
              dark ? (
                <Sun aria-hidden="true" size={16} />
              ) : (
                <Moon aria-hidden="true" size={16} />
              )
            }
            onClick={onToggleTheme}
            variant="secondary"
          >
            {dark ? "Light theme" : "Dark preview"}
          </Button>
          <LinkButton
            href="/"
            icon={<ArrowLeft aria-hidden="true" size={15} />}
            variant="quiet"
          >
            Product page
          </LinkButton>
        </div>
      </div>
    </header>
  );
}

function ColorSwatch({ name, value, role }: (typeof swatches)[number]) {
  return (
    <div className="color-swatch">
      <span
        aria-label={`${name}, ${value}`}
        className="color-swatch__sample"
        style={{ backgroundColor: value }}
      />
      <div>
        <strong>{name}</strong>
        <code>{value}</code>
        <small>{role}</small>
      </div>
    </div>
  );
}

function DesignSystemShowcase() {
  const [dark, setDark] = useState(false);
  const [checked, setChecked] = useState(true);
  const [selectValue, setSelectValue] = useState("surface");
  const [toastVisible, setToastVisible] = useState(false);

  function showToast() {
    setToastVisible(true);
    window.setTimeout(() => setToastVisible(false), 2600);
  }

  return (
    <div className="showcase-shell" data-theme={dark ? "dark" : undefined}>
      <a className="skip-link" href="#showcase-main">
        Skip to showcase
      </a>
      <ShowcaseHeader
        dark={dark}
        onToggleTheme={() => setDark((value) => !value)}
      />
      <main className="showcase-main page-container" id="showcase-main">
        <div className="showcase-topline">
          <Breadcrumb current="Design system" />
          <span className="showcase-topline__note">
            <span />
            Internal component reference
          </span>
        </div>
        <section className="showcase-intro" aria-labelledby="showcase-title">
          <Reveal>
            <p className="eyebrow">AquaSentinel interface foundations</p>
            <h1 id="showcase-title">
              A system for <em>clear thinking.</em>
            </h1>
            <p>
              Brand tokens, accessible components and restrained motion for an
              environmental intelligence platform. All examples are interface
              patterns, not live observations.
            </p>
          </Reveal>
          <div className="showcase-intro__aside">
            <span>04</span>
            <small>
              Design language
              <br />
              and components
            </small>
          </div>
        </section>

        <section
          aria-labelledby="brand-assets-title"
          className="showcase-section"
          id="brand-assets"
        >
          <Reveal>
            <SectionHeading
              eyebrow="01 / Brand"
              id="brand-assets-title"
              title="Supplied identity, thoughtfully placed."
              description="Original artwork stays intact, with its aspect ratio preserved in each placement."
            />
          </Reveal>
          <div className="brand-preview-grid">
            <Surface className="brand-preview brand-preview--wordmark">
              <span className="component-caption">
                Primary wordmark · 2.667:1
              </span>
              <img
                alt="AquaSentinel AI complete wordmark"
                src="/branding/logo-wordmark.png"
              />
              <small>Full symbol and wordmark · light background</small>
            </Surface>
            <Surface className="brand-preview brand-preview--symbol">
              <span className="component-caption">Standalone symbol · 1:1</span>
              <img
                alt="AquaSentinel AI standalone symbol"
                src="/branding/logo.png"
              />
              <small>Compact placement · source artwork retained</small>
            </Surface>
          </div>
        </section>

        <section
          aria-labelledby="palette-title"
          className="showcase-section"
          id="palette"
        >
          <Reveal>
            <SectionHeading
              eyebrow="02 / Color"
              id="palette-title"
              title="Color with a source."
              description="Three colors are sampled from the supplied artwork. Interface neutrals are clearly identified as recommendations."
            />
          </Reveal>
          <div className="swatch-grid">
            {swatches.map((swatch) => (
              <ColorSwatch key={swatch.name} {...swatch} />
            ))}
          </div>
        </section>

        <section
          aria-labelledby="type-title"
          className="showcase-section"
          id="type"
        >
          <Reveal>
            <SectionHeading
              eyebrow="03 / Typography"
              id="type-title"
              title="A quiet, readable hierarchy."
              description="A system sans stack keeps the product self-hosted and dependable across platforms. The raster wordmark is never recreated as live type."
            />
          </Reveal>
          <Surface className="type-specimen">
            <div className="type-specimen__display">
              <span className="component-caption">Display / 64–88</span>
              <p>
                Coastal freshwater,
                <br />
                <em>in context.</em>
              </p>
            </div>
            <Separator />
            <div className="type-specimen__row">
              <span>Heading 2 / 40–44</span>
              <h2>Evidence with a clear lineage</h2>
            </div>
            <div className="type-specimen__row">
              <span>Body / 16</span>
              <p>
                Observations, interpretations and recommendations are presented
                with their sources and limitations in view.
              </p>
            </div>
            <div className="type-specimen__row">
              <span>Label / 12 uppercase</span>
              <strong className="eyebrow">Environmental intelligence</strong>
            </div>
          </Surface>
        </section>

        <section
          aria-labelledby="components-title"
          className="showcase-section"
          id="components"
        >
          <Reveal>
            <SectionHeading
              eyebrow="04 / Interface"
              id="components-title"
              title="Reusable, accessible building blocks."
              description="Custom branded styling paired with native controls and Radix primitives for keyboard and focus behavior."
            />
          </Reveal>
          <div className="component-grid">
            <Surface className="component-panel component-panel--wide">
              <span className="component-caption">Actions</span>
              <div className="component-row component-row--wrap">
                <Button icon={<ArrowRight size={16} />}>Primary action</Button>
                <Button variant="secondary">Secondary</Button>
                <Button variant="quiet">Quiet action</Button>
                <Button variant="inverse">On dark surface</Button>
                <Tooltip content="A concise explanation appears on hover or keyboard focus.">
                  <IconButton label="Show information">
                    <Info aria-hidden="true" size={17} />
                  </IconButton>
                </Tooltip>
                <DropdownRoot>
                  <DropdownTrigger asChild>
                    <IconButton
                      aria-label="More component options"
                      label="More component options"
                    >
                      <Ellipsis size={18} />
                    </IconButton>
                  </DropdownTrigger>
                  <DropdownContent>
                    <DropdownItem className="dropdown-item">
                      View component details
                    </DropdownItem>
                    <DropdownItem className="dropdown-item">
                      Copy token name
                    </DropdownItem>
                  </DropdownContent>
                </DropdownRoot>
              </div>
            </Surface>
            <Surface className="component-panel">
              <span className="component-caption">Status and labels</span>
              <div className="component-row component-row--wrap">
                <StatusBadge label="Foundation" tone="brand" />
                <StatusBadge label="Verified state" tone="success" />
                <StatusBadge label="Needs review" tone="warning" />
                <Badge tone="neutral">Planned capability</Badge>
              </div>
            </Surface>
            <Surface className="component-panel">
              <span className="component-caption">Form controls</span>
              <div className="form-example">
                <div>
                  <Label htmlFor="token-search">Search field</Label>
                  <div className="input-with-icon">
                    <Search aria-hidden="true" size={16} />
                    <Input id="token-search" placeholder="Search components" />
                  </div>
                </div>
                <div>
                  <Label htmlFor="surface-select">Surface preference</Label>
                  <Select
                    label="Surface preference"
                    onValueChange={setSelectValue}
                    options={[
                      { value: "surface", label: "Standard surface" },
                      { value: "raised", label: "Raised surface" },
                      { value: "tint", label: "Tinted surface" },
                    ]}
                    value={selectValue}
                  />
                </div>
                <label className="checkbox-label" htmlFor="quality-note">
                  <Checkbox
                    checked={checked}
                    id="quality-note"
                    onCheckedChange={setChecked}
                  />
                  <span>Preserve source context</span>
                </label>
              </div>
            </Surface>
            <Surface className="component-panel">
              <span className="component-caption">
                Disclosure and confirmation
              </span>
              <div className="component-row component-row--wrap">
                <Dialog
                  description="Dialog patterns use a labelled title, clear description, focus management and a visible close affordance."
                  title="Review a design decision"
                  trigger={<Button variant="secondary">Open dialog</Button>}
                >
                  <div className="dialog-note">
                    <ShieldCheck aria-hidden="true" size={18} />
                    <p>
                      Use dialogs for focused decisions. Keep the primary action
                      clear and the content concise.
                    </p>
                  </div>
                  <div className="dialog-actions">
                    <Button variant="quiet">Cancel</Button>
                    <Button>Understood</Button>
                  </div>
                </Dialog>
                <Tooltip content="Keyboard users can focus this control to read the same guidance.">
                  <IconButton label="Help about controls">
                    <CircleHelp size={17} />
                  </IconButton>
                </Tooltip>
              </div>
            </Surface>
            <Surface className="component-panel component-panel--wide">
              <span className="component-caption">Tabs</span>
              <Tabs className="demo-tabs" defaultValue="measured">
                <TabsList
                  aria-label="Evidence classification"
                  className="tabs-list"
                >
                  <TabsTrigger className="tabs-trigger" value="measured">
                    Measured
                  </TabsTrigger>
                  <TabsTrigger className="tabs-trigger" value="derived">
                    Derived
                  </TabsTrigger>
                  <TabsTrigger className="tabs-trigger" value="proposed">
                    Proposed
                  </TabsTrigger>
                </TabsList>
                <TabsContent className="tabs-content" value="measured">
                  A measured value retains its source, timestamp and instrument
                  limitations.
                </TabsContent>
                <TabsContent className="tabs-content" value="derived">
                  A derived indicator makes its method and inputs available for
                  review.
                </TabsContent>
                <TabsContent className="tabs-content" value="proposed">
                  A proposal remains distinct from an observed or verified
                  location.
                </TabsContent>
              </Tabs>
            </Surface>
            <Surface className="component-panel component-panel--wide">
              <span className="component-caption">Feedback and loading</span>
              <div className="feedback-grid">
                <div className="feedback-skeleton">
                  <span>Loading pattern</span>
                  <Skeleton className="skeleton--title" />
                  <Skeleton />
                  <Skeleton className="skeleton--short" />
                </div>
                <EmptyState
                  description="This pattern is shown without implying that any monitoring station or measurement exists."
                  icon={<Waves size={20} />}
                  title="No content in this example"
                />
                <div className="feedback-toast">
                  <span>Toast notification</span>
                  <Button
                    icon={<Bell size={15} />}
                    onClick={showToast}
                    variant="secondary"
                  >
                    Show confirmation
                  </Button>
                  <Toast
                    message="Preference saved for this preview."
                    visible={toastVisible}
                  />
                </div>
              </div>
            </Surface>
          </div>
        </section>

        <section
          aria-labelledby="motion-title"
          className="showcase-section"
          id="motion"
        >
          <Reveal>
            <SectionHeading
              eyebrow="05 / Motion"
              id="motion-title"
              title="Movement that earns its place."
              description="Reveal and parallax patterns use Motion for React, with reduced-motion preferences respected throughout."
            />
          </Reveal>
          <div className="motion-demo-grid">
            <Surface className="motion-demo-card">
              <div className="motion-demo-card__top">
                <span className="component-caption">Scroll reveal · once</span>
                <Badge tone="brand">Opacity + 18 px</Badge>
              </div>
              <Reveal>
                <div className="reveal-demo">
                  <span className="reveal-demo__icon">
                    <Layers3 size={18} />
                  </span>
                  <div>
                    <strong>Reveal on entry</strong>
                    <p>
                      This panel eases into view once as it enters the viewport.
                    </p>
                  </div>
                </div>
              </Reveal>
              <small>
                Scroll this section out of view and return; it does not replay.
              </small>
            </Surface>
            <Surface className="motion-demo-card motion-demo-card--parallax">
              <div className="motion-demo-card__top">
                <span className="component-caption">Decorative parallax</span>
                <Badge tone="neutral">Not a map</Badge>
              </div>
              <div className="parallax-demo-window">
                <Parallax distance={18}>
                  <div aria-hidden="true" className="parallax-demo-art">
                    <svg fill="none" viewBox="0 0 460 160">
                      <path d="M-20 110C56 60 113 58 177 91c68 35 112 40 173 9 50-26 83-37 131-15" />
                      <path d="M-20 126C55 77 114 74 177 105c67 32 113 38 174 7 50-26 83-36 131-15" />
                      <path d="M-20 142C55 94 114 90 177 120c67 31 113 36 174 5 50-26 83-34 131-14" />
                      <path d="M62 38c38-22 80-20 116-1 38 20 63 20 98 2 29-15 53-18 80-8" />
                    </svg>
                  </div>
                </Parallax>
                <div className="parallax-demo-label">
                  <Waves size={16} />
                  <span>Abstract hydrological lines</span>
                  <small>Decorative only · no geographic data</small>
                </div>
              </div>
              <small>
                Movement is limited to the artwork, not text or analytical
                content.
              </small>
            </Surface>
          </div>
        </section>

        <section
          aria-labelledby="responsive-title"
          className="showcase-section showcase-section--last"
          id="responsive"
        >
          <Reveal>
            <SectionHeading
              eyebrow="06 / Responsive"
              id="responsive-title"
              title="A layout that holds its rhythm."
              description="Spacing and component grids adapt from wide desktop through tablet and mobile widths."
            />
          </Reveal>
          <Surface className="responsive-demo">
            <div className="responsive-demo__devices">
              <span className="device-chip">
                <span className="device-chip__screen device-chip__screen--desktop" />
                Desktop
              </span>
              <span className="device-chip">
                <span className="device-chip__screen device-chip__screen--tablet" />
                Tablet
              </span>
              <span className="device-chip">
                <span className="device-chip__screen device-chip__screen--mobile" />
                Mobile
              </span>
            </div>
            <div className="responsive-demo__cards">
              <div>
                <span>01 / Observe</span>
                <Waves size={17} />
                <strong>Evidence with provenance</strong>
              </div>
              <div>
                <span>02 / Measure</span>
                <Radio size={17} />
                <strong>Field context, preserved</strong>
              </div>
              <div>
                <span>03 / Interpret</span>
                <Compass size={17} />
                <strong>Methods made legible</strong>
              </div>
            </div>
          </Surface>
        </section>

        <section
          aria-label="Implementation notes"
          className="showcase-final-note"
        >
          <div>
            <span className="showcase-final-note__symbol">AS</span>
            <p>
              Designed for clarity, grounded in real brand assets, and ready to
              extend as verified data enters the product.
            </p>
          </div>
          <Link to="/">
            <ArrowLeft size={15} /> Back to AquaSentinel AI
          </Link>
        </section>
      </main>
      <footer className="showcase-footer">
        <div className="page-container">
          <span>AquaSentinel AI · Design system</span>
          <span>
            Internal development route · Not part of the product navigation
          </span>
          <ChevronDown aria-hidden="true" size={15} />
        </div>
      </footer>
    </div>
  );
}

export function DesignSystemPage() {
  return <DesignSystemShowcase />;
}
