# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "R &amp; Data Visualization",
    "R, ggplot2, Shiny, and renv &mdash; from a data frame to a deployed interactive dashboard",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "Load data, look at it, plot it.")
d.h1("R: The Data Frame")
d.p("A data frame is R's table &mdash; rows of observations, columns of variables, like a "
    "spreadsheet you can compute on directly.")
d.code(
    "students <- data.frame(\n"
    "  name = c(\"Ada\", \"Grace\", \"Alan\"),\n"
    "  score = c(92, 88, 95)\n"
    ")\n\n"
    "print(students)\n"
    "mean(students$score)    # 91.67\n"
    "students[students$score > 90, ]   # filter rows"
)
d.p("<font face='Courier'>students$score</font> pulls out the <font face='Courier'>score</font> "
    "column as a vector; <font face='Courier'>students[condition, ]</font> filters rows &mdash; "
    "the comma matters, it means &ldquo;these rows, all columns.&rdquo;")

d.h1("ggplot2: Building a Plot in Layers")
d.code(
    "library(ggplot2)\n\n"
    "ggplot(students, aes(x = name, y = score)) +\n"
    "  geom_col(fill = \"#C1592A\") +\n"
    "  labs(title = \"Student Scores\", x = \"\", y = \"Score\")"
)
d.p("<font face='Courier'>aes()</font> maps data columns to visual properties (x position, y "
    "position, color). Every <font face='Courier'>+</font> adds another layer &mdash; here, "
    "<font face='Courier'>geom_col()</font> draws bars, and <font face='Courier'>labs()</font> "
    "adds titles. This layered approach is ggplot2's entire design philosophy.")

d.h1("Reading a Real File")
d.code(
    "sales <- read.csv(\"sales.csv\")\n"
    "head(sales)              # first 6 rows\n"
    "str(sales)                # column types, at a glance\n"
    "summary(sales$revenue)    # min/max/mean/quartiles in one call"
)
d.exercise(
    "Your first chart from real data",
    "Load any small CSV with <font face='Courier'>read.csv()</font>, print "
    "<font face='Courier'>summary()</font> of one numeric column, then build a "
    "<font face='Courier'>geom_col()</font> or <font face='Courier'>geom_point()</font> chart of "
    "two columns against each other with a title.",
)

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "Reshaping data and locking your package versions.")
d.h1("dplyr: Reshaping Data With a Pipeline")
d.code(
    "library(dplyr)\n\n"
    "students |>\n"
    "  filter(score >= 85) |>\n"
    "  mutate(grade = ifelse(score >= 90, \"A\", \"B\")) |>\n"
    "  arrange(desc(score)) |>\n"
    "  select(name, score, grade)"
)
d.p("The native pipe <font face='Courier'>|&gt;</font> (or the older "
    "<font face='Courier'>%&gt;%</font> from magrittr) passes the result of each line into the "
    "first argument of the next &mdash; <font face='Courier'>filter</font> keeps rows, "
    "<font face='Courier'>mutate</font> adds columns, <font face='Courier'>arrange</font> sorts, "
    "<font face='Courier'>select</font> picks columns, read top to bottom like a sentence.")

d.h1("ggplot2: Facets and Themes")
d.code(
    "ggplot(sales, aes(x = month, y = revenue, color = region)) +\n"
    "  geom_line() +\n"
    "  facet_wrap(~region) +\n"
    "  theme_minimal() +\n"
    "  scale_color_brewer(palette = \"Set2\")"
)
d.p("<font face='Courier'>facet_wrap(~region)</font> splits one plot into a small-multiples grid, "
    "one panel per value of <font face='Courier'>region</font> &mdash; almost always clearer than "
    "cramming everything into one panel with a crowded legend.")

d.h1("renv: Locking Package Versions")
d.p("Just like <font face='Courier'>poetry.lock</font> or <font face='Courier'>package-lock.json"
    "</font>, R projects need pinned dependency versions so an analysis that worked last year "
    "still runs identically today.")
d.code(
    "renv::init()             # start tracking this project's packages\n"
    "install.packages(\"ggplot2\")\n"
    "renv::snapshot()         # records exact versions into renv.lock\n\n"
    "# on another machine, or after cloning the repo:\n"
    "renv::restore()          # installs exactly what renv.lock specifies"
)
d.callout("<b>Commit <font face='Courier'>renv.lock</font> to git, not the </b>"
          "<font face='Courier'>renv/library</font><b> folder.</b> The lock file is small and "
          "portable; the actual installed packages are not and don't need to be &mdash; "
          "<font face='Courier'>renv::restore()</font> rebuilds them from the lock file on any "
          "machine.")

d.exercise(
    "A reproducible mini-analysis",
    "Initialize <font face='Courier'>renv</font> in a new project, install "
    "<font face='Courier'>dplyr</font> and <font face='Courier'>ggplot2</font>, write a short "
    "pipeline that filters and reshapes a dataset, plot it with facets, and snapshot your "
    "environment.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "Shiny: a full interactive app, and deploying it for real.")
d.h1("Shiny: UI and Server, Wired Together")
d.code(
    "library(shiny)\nlibrary(ggplot2)\n\n"
    "# Load/prepare data ONCE, here, outside server(): it doesn't depend on any input.\n"
    "students <- data.frame(\n"
    "  name  = c(\"Ada\", \"Grace\", \"Alan\"),\n"
    "  score = c(92, 88, 95)\n"
    ")\n\n"
    "ui <- fluidPage(\n"
    "  titlePanel(\"Score Explorer\"),\n"
    "  sliderInput(\"min_score\", \"Minimum score:\", 0, 100, 80),\n"
    "  plotOutput(\"scorePlot\")\n"
    ")\n\n"
    "server <- function(input, output) {\n"
    "  output$scorePlot <- renderPlot({\n"
    "    filtered <- students[students$score >= input$min_score, ]\n"
    "    ggplot(filtered, aes(x = name, y = score)) +\n"
    "      geom_col(fill = \"#C1592A\")\n"
    "  })\n"
    "}\n\n"
    "shinyApp(ui, server)",
    "app.R",
)
d.p("<font face='Courier'>ui</font> declares what's on screen; <font face='Courier'>server</font> "
    "declares how outputs react to inputs. Every time the slider moves, "
    "<font face='Courier'>input$min_score</font> updates and "
    "<font face='Courier'>renderPlot()</font> re-runs automatically &mdash; there's no manual "
    "event-listener wiring, Shiny's reactivity model handles it.")

d.h1("Reactive Expressions: Don't Repeat Filtering Logic")
d.code(
    "server <- function(input, output) {\n"
    "  filtered_data <- reactive({\n"
    "    students[students$score >= input$min_score, ]\n"
    "  })\n\n"
    "  output$scorePlot <- renderPlot({\n"
    "    ggplot(filtered_data(), aes(x = name, y = score)) + geom_col()\n"
    "  })\n\n"
    "  output$countText <- renderText({\n"
    "    paste(nrow(filtered_data()), \"students shown\")\n"
    "  })\n"
    "}"
)
d.callout("<b>Without <font face='Courier'>reactive()</font>:</b> if two outputs both need the "
          "filtered data, writing the filter logic inline in each one means it runs (and can "
          "drift out of sync) twice. Wrapping shared logic in <font face='Courier'>reactive()</font> "
          "computes it once and caches it until an input it depends on actually changes.")

d.h1("Deploying a Shiny App")
d.table(
    ["Option", "Good for"],
    [
        ["shinyapps.io", "Fastest path to a public URL, free tier for small apps"],
        ["Shiny Server (self-hosted)", "Full control, internal company tools"],
        ["Docker + a cloud host", "Same reproducibility guarantees as any other containerized app"],
    ],
    [1.9 * 72, 4.6 * 72],
)
d.code(
    "# Pin the R version to the one recorded in renv.lock, never :latest\n"
    "FROM rocker/shiny:4.4.1\n\n"
    "# renv has to be installed before it can restore anything\n"
    "RUN R -e 'install.packages(\"renv\")'\n\n"
    "# Copy the lock file first: this slow layer stays cached until the packages change\n"
    "COPY renv.lock /srv/shiny-server/renv.lock\n"
    "RUN R -e 'renv::restore(lockfile = \"/srv/shiny-server/renv.lock\")'\n\n"
    "COPY app.R /srv/shiny-server/app.R\n"
    "EXPOSE 3838",
    "Dockerfile — the pattern from the Docker & Orchestration guide, applied to Shiny",
)
d.callout("<b>Two traps in this Dockerfile.</b> A base image tagged "
          "<font face='Courier'>:latest</font> can move to a newer R than your analysis was locked "
          "against, silently undoing everything <font face='Courier'>renv.lock</font> is for &mdash; "
          "pin the tag to the <font face='Courier'>R</font> version recorded in the lock file. And "
          "<font face='Courier'>renv::restore()</font> only works once the "
          "<font face='Courier'>renv</font> package itself is installed; on a fresh image it fails "
          "with &ldquo;there is no package called renv.&rdquo;")

d.h1("Performance: Don't Recompute What Hasn't Changed")
d.bullets([
    "Load and clean data once, outside <font face='Courier'>server()</font>, if it doesn't depend "
    "on user input.",
    "Use <font face='Courier'>reactive()</font> for anything expensive that feeds more than one "
    "output.",
    "For genuinely large datasets, pre-aggregate in the database (or with "
    "<font face='Courier'>dplyr</font>) rather than pulling every raw row into R and filtering "
    "client-side.",
])

d.exercise(
    "A deployed dashboard",
    "Turn your Intermediate pipeline into a Shiny app: a filter input, a "
    "<font face='Courier'>reactive()</font> wrapping the shared filtered data, a "
    "<font face='Courier'>ggplot2</font> output, and a text output showing row counts. Containerize "
    "it with the Dockerfile pattern above, including <font face='Courier'>renv::restore()</font> "
    "so the image's package versions match your locked <font face='Courier'>renv.lock</font>.",
)

d.build(pdf_path("r-and-data-viz"), "R & Data Visualization")
print("Built PDF")
