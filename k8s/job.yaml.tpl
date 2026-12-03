# Job indexado de detección de bordes. scripts/correr-job.sh llena las ${VARIABLES} con envsubst.
apiVersion: batch/v1
kind: Job
metadata:
  name: bordes-${CORRIDA}
  labels:
    app: bordes
spec:
  completionMode: Indexed          # cada pod recibe JOB_COMPLETION_INDEX = 0..completions-1
  completions: ${COMPLETIONS}      # número de tareas (16 en el barrido)
  parallelism: ${PARALLELISM}      # cuántos pods corren al mismo tiempo
  backoffLimitPerIndex: 1          # cada índice se puede reintentar 1 vez sin afectar a los demás
  maxFailedIndexes: 2              # si fallan más de 2 índices, el Job completo se marca como fallido
  template:
    metadata:
      labels:
        app: bordes
    spec:
      restartPolicy: Never         # obligatorio con backoffLimitPerIndex
      securityContext:
        runAsUser: 1000            # escribe los resultados con el usuario normal de la laptop
        runAsGroup: 1000
      # Reparte los pods entre los nodos en lugar de amontonarlos en uno
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: bordes
      containers:
        - name: worker
          image: bordes:1.0
          imagePullPolicy: Never   # la imagen se carga con kind load, no se descarga
          env:
            - name: TOTAL_TAREAS
              value: "${COMPLETIONS}"
            - name: ESTRATEGIA
              value: "${ESTRATEGIA}"
            - name: MAX_FOTOS
              value: "${MAX_FOTOS}"
            - name: GUARDAR_BORDES
              value: "${GUARDAR_BORDES}"
            - name: CORRIDA
              value: "${CORRIDA}"
            - name: FALLAR_INDICE
              value: "${FALLAR_INDICE}"
            - name: NODE_NAME       # nombre del nodo donde corre el pod
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          resources:
            requests:              # lo que el scheduler le reserva al pod
              cpu: "1"
              memory: 512Mi
            limits:                # lo máximo que puede usar
              cpu: "1"
              memory: 1Gi
          volumeMounts:
            - name: datos
              mountPath: /data
      volumes:
        - name: datos
          hostPath:
            path: /data            # la carpeta datos/ montada en cada nodo de kind
            type: Directory
