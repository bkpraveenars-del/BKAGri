import Link from 'next/link';
import {
  BarChart2,
  GitBranch,
  Globe,
  Dna,
  Calculator,
  Bot,
  ArrowRight,
  ChevronRight,
  Leaf,
} from 'lucide-react';

const features = [
  {
    icon: BarChart2,
    title: 'Field Trials & ANOVA',
    description:
      'Automated analysis of randomized complete block designs, split-plot, and lattice designs with full ANOVA tables and mean comparisons.',
  },
  {
    icon: GitBranch,
    title: 'Mating Designs',
    description:
      'North Carolina designs, diallel crosses, and line × tester analysis for estimating combining ability and heritability.',
  },
  {
    icon: Globe,
    title: 'GxE & Stability',
    description:
      'Genotype × environment interaction analysis, AMMI models, GGE biplots, and Eberhart-Russell stability statistics.',
  },
  {
    icon: Dna,
    title: 'Genomic Selection',
    description:
      'GBLUP, rrBLUP, and machine learning models for genomic prediction with cross-validation and accuracy metrics.',
  },
  {
    icon: Calculator,
    title: 'Classical Statistics',
    description:
      'Descriptive statistics, correlation matrices, PCA, cluster analysis, and regression models with publication-ready outputs.',
  },
  {
    icon: Bot,
    title: 'AI Interpretation',
    description:
      'Large language model-powered interpretation of results with plain-language summaries and actionable breeding recommendations.',
  },
];

const steps = [
  {
    number: '01',
    title: 'Upload Your Data',
    description:
      'Drag and drop CSV, XLS, or XLSX files. Our AI automatically detects the data type and validates the format.',
  },
  {
    number: '02',
    title: 'AI Analyzes Everything',
    description:
      'Select your analysis type and let PHENOVISTA run the appropriate statistical models and generate visualizations.',
  },
  {
    number: '03',
    title: 'Download Reports',
    description:
      'Export publication-ready reports in Word, PDF, or Excel format with tables, charts, and AI-written interpretation.',
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-white font-sans">
      {/* ── Header ── */}
      <header className="fixed top-0 left-0 right-0 z-50 bg-primary-600/95 backdrop-blur-sm border-b border-primary-500/30">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          {/* Logo */}
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-accent-500 rounded-lg flex items-center justify-center">
              <Leaf className="w-5 h-5 text-white" />
            </div>
            <span className="text-white font-bold text-xl tracking-tight">PHENOVISTA</span>
          </div>

          {/* Nav */}
          <nav className="hidden md:flex items-center gap-8">
            <a href="#features" className="text-primary-200 hover:text-white text-sm font-medium transition-colors">
              Features
            </a>
            <a href="#how-it-works" className="text-primary-200 hover:text-white text-sm font-medium transition-colors">
              How It Works
            </a>
            <Link href="/login" className="text-primary-200 hover:text-white text-sm font-medium transition-colors">
              Sign In
            </Link>
            <Link
              href="/register"
              className="bg-accent-500 hover:bg-accent-600 text-white text-sm font-semibold px-4 py-2 rounded-lg transition-colors"
            >
              Get Started
            </Link>
          </nav>
        </div>
      </header>

      {/* ── Hero ── */}
      <section className="relative min-h-screen flex items-center bg-gradient-to-br from-primary-900 via-primary-700 to-primary-600 overflow-hidden pt-16">
        {/* Background decoration */}
        <div className="absolute inset-0 overflow-hidden pointer-events-none">
          <div className="absolute -top-40 -right-40 w-96 h-96 bg-accent-500/10 rounded-full blur-3xl" />
          <div className="absolute bottom-20 -left-20 w-80 h-80 bg-primary-400/10 rounded-full blur-3xl" />
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-primary-800/30 rounded-full blur-3xl" />
        </div>

        <div className="relative max-w-7xl mx-auto px-6 py-24 text-center">
          {/* Badge */}
          <div className="inline-flex items-center gap-2 bg-primary-800/60 border border-primary-500/40 rounded-full px-4 py-2 mb-8">
            <span className="w-2 h-2 bg-accent-400 rounded-full animate-pulse" />
            <span className="text-primary-100 text-sm font-medium">AI-Powered Plant Breeding Platform</span>
          </div>

          <h1 className="text-5xl md:text-6xl lg:text-7xl font-extrabold text-white leading-tight mb-6 tracking-tight">
            See Your Breeding Data{' '}
            <span className="text-accent-400">in a New Light</span>
          </h1>

          <p className="text-xl md:text-2xl text-primary-200 max-w-3xl mx-auto mb-12 leading-relaxed font-light">
            AI-powered plant breeding analysis for field trials, genomics, and beyond. Turn raw data into
            actionable insights in minutes.
          </p>

          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <Link
              href="/register"
              className="inline-flex items-center justify-center gap-2 bg-accent-500 hover:bg-accent-400 text-white font-semibold text-lg px-8 py-4 rounded-xl transition-all shadow-lg shadow-accent-900/30 hover:shadow-accent-900/50 hover:-translate-y-0.5"
            >
              Get Started Free
              <ArrowRight className="w-5 h-5" />
            </Link>
            <a
              href="#how-it-works"
              className="inline-flex items-center justify-center gap-2 bg-white/10 hover:bg-white/20 text-white font-semibold text-lg px-8 py-4 rounded-xl border border-white/20 transition-all hover:-translate-y-0.5"
            >
              Learn More
              <ChevronRight className="w-5 h-5" />
            </a>
          </div>

          {/* Stats */}
          <div className="mt-20 grid grid-cols-3 gap-8 max-w-2xl mx-auto">
            {[
              { value: '10+', label: 'Analysis Types' },
              { value: '99%', label: 'Accuracy Rate' },
              { value: '<2min', label: 'Average Analysis Time' },
            ].map((stat) => (
              <div key={stat.label} className="text-center">
                <div className="text-3xl font-bold text-accent-400 mb-1">{stat.value}</div>
                <div className="text-primary-300 text-sm">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Quote Cards ── */}
      <section className="bg-primary-800 py-20">
        <div className="max-w-5xl mx-auto px-6">
          <div className="grid md:grid-cols-2 gap-8">
            {/* OSHO Quote */}
            <div className="relative bg-gradient-to-br from-accent-600 to-accent-700 rounded-2xl p-8 shadow-xl overflow-hidden">
              <div className="absolute top-0 right-0 w-32 h-32 bg-accent-500/30 rounded-full -translate-y-8 translate-x-8 blur-2xl" />
              <div className="relative">
                <div className="text-accent-200 text-5xl font-serif leading-none mb-4">"</div>
                <blockquote className="text-white text-lg font-medium leading-relaxed mb-6">
                  Creativity is the greatest rebellion in existence.
                </blockquote>
                <div className="border-t border-accent-500/40 pt-4">
                  <p className="text-accent-100 font-semibold">— Osho</p>
                  <p className="text-accent-300 text-sm mt-1 italic">For our Students</p>
                </div>
              </div>
            </div>

            {/* Brahma Kumaris Quote */}
            <div className="relative bg-gradient-to-br from-primary-600 to-primary-700 rounded-2xl p-8 shadow-xl border border-primary-500/40 overflow-hidden">
              <div className="absolute top-0 right-0 w-32 h-32 bg-primary-500/30 rounded-full -translate-y-8 translate-x-8 blur-2xl" />
              <div className="relative">
                <div className="text-primary-300 text-5xl font-serif leading-none mb-4">"</div>
                <blockquote className="text-white text-lg font-medium leading-relaxed mb-6">
                  When you have the power of silence, solutions emerge on their own.
                </blockquote>
                <div className="border-t border-primary-500/40 pt-4">
                  <p className="text-primary-100 font-semibold">— Brahma Kumaris</p>
                  <p className="text-primary-300 text-sm mt-1 italic">For our Scientists</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Features ── */}
      <section id="features" className="py-24 bg-primary-50">
        <div className="max-w-7xl mx-auto px-6">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-bold text-primary-900 mb-4">
              Everything Your Breeding Program Needs
            </h2>
            <p className="text-lg text-gray-600 max-w-2xl mx-auto">
              From classical field trial statistics to cutting-edge genomic prediction, PHENOVISTA covers
              the full spectrum of plant breeding analytics.
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
            {features.map((feature) => {
              const Icon = feature.icon;
              return (
                <div
                  key={feature.title}
                  className="bg-white rounded-2xl p-8 shadow-sm border border-primary-100 hover:shadow-md hover:border-primary-200 transition-all group"
                >
                  <div className="w-12 h-12 bg-primary-100 rounded-xl flex items-center justify-center mb-6 group-hover:bg-primary-600 transition-colors">
                    <Icon className="w-6 h-6 text-primary-600 group-hover:text-white transition-colors" />
                  </div>
                  <h3 className="text-lg font-bold text-primary-900 mb-3">{feature.title}</h3>
                  <p className="text-gray-600 leading-relaxed text-sm">{feature.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ── How It Works ── */}
      <section id="how-it-works" className="py-24 bg-white">
        <div className="max-w-5xl mx-auto px-6">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-bold text-primary-900 mb-4">How It Works</h2>
            <p className="text-lg text-gray-600">Three simple steps from raw data to publication-ready results.</p>
          </div>

          <div className="relative">
            {/* Connector line */}
            <div className="hidden md:block absolute top-12 left-[calc(16.67%+2rem)] right-[calc(16.67%+2rem)] h-0.5 bg-gradient-to-r from-primary-200 via-accent-300 to-primary-200" />

            <div className="grid md:grid-cols-3 gap-12">
              {steps.map((step, index) => (
                <div key={step.number} className="relative text-center">
                  <div
                    className={`w-24 h-24 mx-auto rounded-2xl flex items-center justify-center mb-6 shadow-lg ${
                      index === 1
                        ? 'bg-accent-500 shadow-accent-200'
                        : 'bg-primary-600 shadow-primary-200'
                    }`}
                  >
                    <span className="text-white text-2xl font-black">{step.number}</span>
                  </div>
                  <h3 className="text-xl font-bold text-primary-900 mb-3">{step.title}</h3>
                  <p className="text-gray-600 leading-relaxed">{step.description}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="text-center mt-16">
            <Link
              href="/register"
              className="inline-flex items-center gap-2 bg-primary-600 hover:bg-primary-700 text-white font-semibold text-lg px-10 py-4 rounded-xl transition-all shadow-lg shadow-primary-900/20 hover:-translate-y-0.5"
            >
              Start Your Free Analysis
              <ArrowRight className="w-5 h-5" />
            </Link>
          </div>
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="bg-primary-900 py-12">
        <div className="max-w-7xl mx-auto px-6">
          <div className="flex flex-col md:flex-row items-center justify-between gap-6">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 bg-accent-500 rounded-lg flex items-center justify-center">
                <Leaf className="w-5 h-5 text-white" />
              </div>
              <span className="text-white font-bold text-xl tracking-tight">PHENOVISTA</span>
            </div>
            <p className="text-primary-400 text-sm">
              © 2026 PHENOVISTA. AI-powered plant breeding analysis platform.
            </p>
            <div className="flex gap-6">
              <Link href="/login" className="text-primary-400 hover:text-white text-sm transition-colors">
                Sign In
              </Link>
              <Link href="/register" className="text-primary-400 hover:text-white text-sm transition-colors">
                Register
              </Link>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
