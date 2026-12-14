{{- define "evonet-studio.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "evonet-studio.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- if contains $name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
{{- end -}}

{{- define "evonet-studio.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
app.kubernetes.io/name: {{ include "evonet-studio.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- define "evonet-studio.selectorLabels" -}}
app.kubernetes.io/name: {{ include "evonet-studio.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "evonet-studio.acceleratorResourceKey" -}}
{{- $t := lower (default "none" .) -}}
{{- if or (eq $t "nvidia") (eq $t "cuda") -}}
nvidia.com/gpu
{{- else if or (eq $t "amd") (eq $t "rocm") -}}
amd.com/gpu
{{- else if or (eq $t "intel") (eq $t "xpu") -}}
gpu.intel.com/xe
{{- else if or (eq $t "tpu") (eq $t "tpu_xla") -}}
google.com/tpu
{{- else if eq $t "neuron" -}}
aws.amazon.com/neuron
{{- end -}}
{{- end -}}
