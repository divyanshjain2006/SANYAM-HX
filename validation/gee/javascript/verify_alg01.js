// Earth Engine Code Editor helper for the SYNTHETIC ALG-01 exported point table.
// Supply an approved local-fixture asset only during an authorized validation run.
// The functions below perform no authentication, asset creation, or export on their own.

function unitVector(row) {
  var phi = row.getNumber('latitude').multiply(Math.PI / 180);
  var lambda = row.getNumber('longitude').multiply(Math.PI / 180);
  var cosPhi = ee.Number(ee.Algorithms.If(row.getNumber('latitude').abs().eq(90), 0, phi.cos()));
  return [cosPhi.multiply(lambda.cos()), cosPhi.multiply(lambda.sin()), phi.sin()];
}

function centralAngle(left, right) {
  var a = unitVector(left);
  var b = unitVector(right);
  var x = a[1].multiply(b[2]).subtract(a[2].multiply(b[1]));
  var y = a[2].multiply(b[0]).subtract(a[0].multiply(b[2]));
  var z = a[0].multiply(b[1]).subtract(a[1].multiply(b[0]));
  var crossNorm = x.pow(2).add(y.pow(2)).add(z.pow(2)).sqrt();
  var dot = a[0].multiply(b[0]).add(a[1].multiply(b[1])).add(a[2].multiply(b[2]));
  // Earth Engine takes the x component as receiver and the y component as argument.
  return dot.atan2(crossNorm);
}

function syntheticCandidates(observations, distanceM, timeS) {
  var eligible = observations
    .filter(ee.Filter.eq('data_origin', 'SYNTHETIC'))
    .filter(ee.Filter.notNull(['longitude', 'latitude', 'epoch_ms', 'observation_id']))
    .filter(ee.Filter.eq('source_detection', true))
    .filter(ee.Filter.inList('precision', ['MINUTE', 'SECOND', 'MILLISECOND', 'MICROSECOND']));
  var modis = eligible.filter(ee.Filter.eq('instrument', 'MODIS'));
  var viirs = eligible.filter(ee.Filter.eq('instrument', 'VIIRS'));
  // Fixture has whole-second timestamps and no granule-support labels or blocking QC.
  var temporalGate = ee.Filter.maxDifference({
    difference: timeS * 1000,
    leftField: 'epoch_ms',
    rightField: 'epoch_ms'
  });
  var timePairs = ee.FeatureCollection(ee.Join.inner('modis', 'viirs').apply(modis, viirs, temporalGate));
  return timePairs.map(function (pair) {
    var m = ee.Feature(pair.get('modis'));
    var v = ee.Feature(pair.get('viirs'));
    var mId = m.getString('observation_id');
    var vId = v.getString('observation_id');
    return ee.Feature(null, {
      data_origin: 'SYNTHETIC',
      modis_observation_id: mId,
      viirs_observation_id: vId,
      pair_key: mId.cat('|').cat(vId),
      distance_limit_m: distanceM,
      time_limit_s: timeS,
      earth_radius_m: 6371000,
      centroid_distance_m: centralAngle(m, v).multiply(6371000),
      acquisition_delta_s: m.getNumber('epoch_ms').subtract(v.getNumber('epoch_ms')).abs().divide(1000)
    });
  }).filter(ee.Filter.lte('centroid_distance_m', distanceM))
    .filter(ee.Filter.lte('acquisition_delta_s', timeS))
    .sort('pair_key');
}

function syntheticSensitivityGrid(observations) {
  var results = ee.FeatureCollection([]);
  [500, 1000, 2000, 5000].forEach(function (distance) {
    [300, 900, 1800, 3600].forEach(function (seconds) {
      results = results.merge(syntheticCandidates(observations, distance, seconds));
    });
  });
  return results;
}

// For an authorized run, load the asset and explicitly choose where to export.
// var input = ee.FeatureCollection('projects/APPROVED_PROJECT/assets/APPROVED_FIXTURE');
// print(syntheticCandidates(input, 2000, 1800));
// Export.table.toDrive({collection: syntheticSensitivityGrid(input), fileFormat: 'CSV',
//   description: 'alg01_synthetic_reference'});
